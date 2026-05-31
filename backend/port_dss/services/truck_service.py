"""
port_dss.services.truck_service
────────────────────────────────
Domain logic for truck registration, trip management, gate event processing,
and queue prioritization.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import structlog

from port_dss.core.events import emit, Events
from port_dss.core.redis import cache_set, LiveStateKeys
from port_dss.models import Truck, TruckTrip, TripStatus, TruckStatus
from port_dss.schemas import TruckCreate, TripCreate, TripGateEvent

log = structlog.get_logger(__name__)


class TruckService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Truck CRUD ────────────────────────────────────────────────────────────

    async def list_trucks(self, status: Optional[TruckStatus] = None) -> list[Truck]:
        q = select(Truck)
        if status:
            q = q.where(Truck.status == status)
        result = await self.db.execute(q.order_by(Truck.license_plate))
        return list(result.scalars().all())

    async def get_truck(self, truck_id: uuid.UUID) -> Truck | None:
        return await self.db.get(Truck, truck_id)

    async def get_truck_by_rfid(self, rfid_tag: str) -> Truck | None:
        q = select(Truck).where(Truck.rfid_tag == rfid_tag)
        result = await self.db.execute(q)
        return result.scalar_one_or_none()

    async def create_truck(self, data: TruckCreate) -> Truck:
        truck = Truck(**data.model_dump())
        self.db.add(truck)
        await self.db.flush()
        log.info("truck_created", truck_id=str(truck.id), plate=truck.license_plate)
        return truck

    # ── Trip CRUD ─────────────────────────────────────────────────────────────

    async def list_trips(
        self,
        truck_id: Optional[uuid.UUID] = None,
        status: Optional[TripStatus] = None,
        allocation_id: Optional[uuid.UUID] = None,
    ) -> list[TruckTrip]:
        q = select(TruckTrip).options(selectinload(TruckTrip.truck))
        if truck_id:
            q = q.where(TruckTrip.truck_id == truck_id)
        if status:
            q = q.where(TruckTrip.status == status)
        if allocation_id:
            q = q.where(TruckTrip.allocation_id == allocation_id)
        result = await self.db.execute(q.order_by(TruckTrip.scheduled_gate_in.asc().nullslast()))
        return list(result.scalars().all())

    async def create_trip(self, data: TripCreate) -> TruckTrip:
        trip = TruckTrip(**data.model_dump())
        self.db.add(trip)
        await self.db.flush()
        log.info("trip_created", trip_id=str(trip.id), truck_id=str(data.truck_id))
        return trip

    # ── Gate event processing ─────────────────────────────────────────────────

    async def process_gate_in(self, event: TripGateEvent) -> TruckTrip | None:
        """
        Handle a truck arriving at the gate.
        Identifies the truck by RFID or truck_id, finds its next SCHEDULED trip,
        marks it GATE_IN, updates wait time, and emits an event.
        """
        truck = await self._resolve_truck(event)
        if not truck:
            log.warning("gate_in_truck_not_found", rfid=event.rfid_tag)
            return None

        # Find the next scheduled trip for this truck
        trip = await self._next_trip(truck.id)
        if not trip:
            log.warning("gate_in_no_scheduled_trip", truck_id=str(truck.id))
            return None

        trip.status          = TripStatus.GATE_IN
        trip.actual_gate_in  = event.event_time
        truck.status         = TruckStatus.AT_GATE

        # Calculate how many minutes the truck is early/late vs schedule
        if trip.scheduled_gate_in:
            delta = (event.event_time - trip.scheduled_gate_in).total_seconds() / 60
            trip.actual_wait_minutes = max(0, int(delta))  # positive = late/waiting

        await self.db.flush()
        await emit(Events.TRUCK_GATE_IN, {
            "truck_id": str(truck.id),
            "trip_id":  str(trip.id),
            "time":     event.event_time.isoformat(),
        })

        # Refresh the live queue cache
        await self._refresh_queue_cache()
        return trip

    async def process_gate_out(self, event: TripGateEvent) -> TruckTrip | None:
        """
        Handle a truck departing through the exit gate.
        """
        truck = await self._resolve_truck(event)
        if not truck:
            return None

        q = select(TruckTrip).where(
            and_(
                TruckTrip.truck_id == truck.id,
                TruckTrip.status.in_([TripStatus.GATE_IN, TripStatus.IN_PROGRESS]),
            )
        )
        result = await self.db.execute(q)
        trip = result.scalar_one_or_none()

        if not trip:
            return None

        trip.status         = TripStatus.COMPLETED
        trip.actual_gate_out= event.event_time
        truck.status        = TruckStatus.AVAILABLE

        await self.db.flush()
        await emit(Events.TRUCK_GATE_OUT, {
            "truck_id": str(truck.id),
            "trip_id":  str(trip.id),
            "time":     event.event_time.isoformat(),
        })
        await self._refresh_queue_cache()
        return trip

    # ── Queue analytics ───────────────────────────────────────────────────────

    async def get_queue_snapshot(self) -> dict:
        """
        Returns the current queue state: trucks waiting, their priorities,
        and per-truck wait times. Used by the live dashboard.
        """
        in_queue = await self.list_trips(status=TripStatus.SCHEDULED)
        at_gate  = await self.list_trips(status=TripStatus.GATE_IN)

        now = datetime.now(timezone.utc)

        queue_items = []
        for trip in sorted(in_queue, key=lambda t: (t.priority, t.scheduled_gate_in or now)):
            wait_min = 0
            if trip.scheduled_gate_in:
                wait_min = max(0, int((now - trip.scheduled_gate_in).total_seconds() / 60))
            queue_items.append({
                "trip_id":      str(trip.id),
                "truck_id":     str(trip.truck_id),
                "priority":     trip.priority,
                "scheduled_at": trip.scheduled_gate_in.isoformat() if trip.scheduled_gate_in else None,
                "wait_minutes": wait_min,
                "containers":   len(trip.container_ids),
            })

        result = {
            "trucks_queued":         len(in_queue),
            "trucks_at_gate":        len(at_gate),
            "avg_wait_minutes":      (
                sum(i["wait_minutes"] for i in queue_items) / len(queue_items)
                if queue_items else 0.0
            ),
            "queue": queue_items,
        }
        return result

    async def average_wait_time(self, n_trips: int = 50) -> float:
        """Average actual wait time in minutes over the last N completed trips."""
        q = (
            select(func.avg(TruckTrip.actual_wait_minutes))
            .where(
                and_(
                    TruckTrip.status == TripStatus.COMPLETED,
                    TruckTrip.actual_wait_minutes.isnot(None),
                )
            )
            .limit(n_trips)
        )
        result = await self.db.execute(q)
        avg = result.scalar_one_or_none()
        return round(float(avg or 0.0), 2)

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _resolve_truck(self, event: TripGateEvent) -> Truck | None:
        if event.rfid_tag:
            return await self.get_truck_by_rfid(event.rfid_tag)
        if event.truck_id:
            return await self.get_truck(event.truck_id)
        return None

    async def _next_trip(self, truck_id: uuid.UUID) -> TruckTrip | None:
        q = (
            select(TruckTrip)
            .where(
                and_(
                    TruckTrip.truck_id == truck_id,
                    TruckTrip.status == TripStatus.SCHEDULED,
                )
            )
            .order_by(TruckTrip.scheduled_gate_in.asc().nullslast())
            .limit(1)
        )
        result = await self.db.execute(q)
        return result.scalar_one_or_none()

    async def _refresh_queue_cache(self) -> None:
        snapshot = await self.get_queue_snapshot()
        await cache_set(LiveStateKeys.truck_queue(), snapshot)
        await emit(Events.TRUCK_QUEUE_UPDATED, snapshot)
