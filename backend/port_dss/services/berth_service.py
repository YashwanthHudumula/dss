"""
port_dss.services.berth_service
────────────────────────────────
Domain logic for berth management, allocation CRUD, and conflict detection.
This layer sits between the API handlers and the database; it also emits
domain events so the WebSocket hub and optimizer can react.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_, select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import structlog

from port_dss.core.events import emit, Events
from port_dss.models import (
    Berth, BerthAllocation, AllocationStatus, Vessel, VesselStatus,
)
from port_dss.schemas import AllocationCreate, AllocationStatusUpdate, BerthCreate, BerthUpdate

log = structlog.get_logger(__name__)


class BerthConflictError(Exception):
    """Raised when an allocation would overlap an existing confirmed one."""
    def __init__(self, conflicting_id: uuid.UUID):
        self.conflicting_id = conflicting_id
        super().__init__(f"Conflicts with existing allocation {conflicting_id}")


class BerthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Berth CRUD ────────────────────────────────────────────────────────────

    async def list_berths(self, active_only: bool = True) -> list[Berth]:
        q = select(Berth)
        if active_only:
            q = q.where(Berth.is_active == True)
        result = await self.db.execute(q.order_by(Berth.code))
        return list(result.scalars().all())

    async def get_berth(self, berth_id: uuid.UUID) -> Berth | None:
        return await self.db.get(Berth, berth_id)

    async def create_berth(self, data: BerthCreate) -> Berth:
        berth = Berth(**data.model_dump())
        self.db.add(berth)
        await self.db.flush()
        log.info("berth_created", berth_id=str(berth.id), code=berth.code)
        return berth

    async def update_berth(self, berth_id: uuid.UUID, data: BerthUpdate) -> Berth | None:
        berth = await self.get_berth(berth_id)
        if not berth:
            return None
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(berth, field, value)
        await self.db.flush()
        return berth

    # ── Allocation CRUD ───────────────────────────────────────────────────────

    async def list_allocations(
        self,
        berth_id: Optional[uuid.UUID] = None,
        vessel_id: Optional[uuid.UUID] = None,
        status: Optional[AllocationStatus] = None,
        from_time: Optional[datetime] = None,
        to_time: Optional[datetime] = None,
    ) -> list[BerthAllocation]:
        q = (
            select(BerthAllocation)
            .options(
                selectinload(BerthAllocation.vessel),
                selectinload(BerthAllocation.berth),
            )
        )
        if berth_id:
            q = q.where(BerthAllocation.berth_id == berth_id)
        if vessel_id:
            q = q.where(BerthAllocation.vessel_id == vessel_id)
        if status:
            q = q.where(BerthAllocation.status == status)
        if from_time:
            q = q.where(BerthAllocation.end_time >= from_time)
        if to_time:
            q = q.where(BerthAllocation.start_time <= to_time)
        result = await self.db.execute(q.order_by(BerthAllocation.start_time))
        return list(result.scalars().all())

    async def get_allocation(self, allocation_id: uuid.UUID) -> BerthAllocation | None:
        return await self.db.get(
            BerthAllocation,
            allocation_id,
            options=[
                selectinload(BerthAllocation.vessel),
                selectinload(BerthAllocation.berth),
                selectinload(BerthAllocation.crane_assignments),
            ],
        )

    async def create_allocation(
        self, data: AllocationCreate, schedule_run_id: Optional[uuid.UUID] = None
    ) -> BerthAllocation:
        """
        Create a berth allocation after checking for conflicts.
        Only CONFIRMED and ACTIVE allocations are considered blocking.
        PROPOSED allocations (from the optimizer) can overlap and will be
        resolved by the operator.
        """
        conflicts = await self._find_conflicts(
            data.berth_id, data.start_time, data.end_time
        )
        if conflicts:
            raise BerthConflictError(conflicts[0].id)

        allocation = BerthAllocation(
            **data.model_dump(),
            schedule_run_id=schedule_run_id,
        )
        self.db.add(allocation)
        await self.db.flush()

        await emit(Events.BERTH_ALLOCATED, {
            "allocation_id": str(allocation.id),
            "berth_id":      str(allocation.berth_id),
            "vessel_id":     str(allocation.vessel_id),
            "start_time":    allocation.start_time.isoformat(),
            "end_time":      allocation.end_time.isoformat(),
        })
        log.info("allocation_created", allocation_id=str(allocation.id))
        return allocation

    async def update_allocation_status(
        self, allocation_id: uuid.UUID, data: AllocationStatusUpdate
    ) -> BerthAllocation | None:
        allocation = await self.get_allocation(allocation_id)
        if not allocation:
            return None
        old_status = allocation.status
        allocation.status = data.status

        # Transition vessel status when allocation becomes active
        if data.status == AllocationStatus.ACTIVE and allocation.vessel:
            allocation.vessel.status = VesselStatus.BERTHED

        if data.status == AllocationStatus.COMPLETED and allocation.vessel:
            allocation.vessel.status = VesselStatus.DEPARTED

        await self.db.flush()
        log.info(
            "allocation_status_updated",
            allocation_id=str(allocation_id),
            old=old_status,
            new=data.status,
        )
        return allocation

    async def delete_allocation(self, allocation_id: uuid.UUID) -> bool:
        allocation = await self.db.get(BerthAllocation, allocation_id)
        if not allocation:
            return False
        await self.db.delete(allocation)
        await self.db.flush()
        return True

    # ── Conflict detection ────────────────────────────────────────────────────

    async def _find_conflicts(
        self,
        berth_id: uuid.UUID,
        start_time: datetime,
        end_time: datetime,
        exclude_id: Optional[uuid.UUID] = None,
    ) -> list[BerthAllocation]:
        """
        Return any CONFIRMED or ACTIVE allocations for this berth that overlap
        the requested [start_time, end_time) window.
        Two windows [a, b) and [c, d) overlap when a < d AND c < b.
        """
        q = select(BerthAllocation).where(
            and_(
                BerthAllocation.berth_id == berth_id,
                BerthAllocation.status.in_([
                    AllocationStatus.CONFIRMED, AllocationStatus.ACTIVE
                ]),
                BerthAllocation.start_time < end_time,
                BerthAllocation.end_time   > start_time,
            )
        )
        if exclude_id:
            q = q.where(BerthAllocation.id != exclude_id)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def detect_all_conflicts(self) -> list[dict]:
        """
        Scan the upcoming 72 hours for any PROPOSED allocations that would
        conflict with CONFIRMED ones.  Returns a list of conflict descriptors
        for the dashboard alert feed.
        """
        now = datetime.now(timezone.utc)
        horizon = now + timedelta(hours=72)

        proposed = await self.list_allocations(
            status=AllocationStatus.PROPOSED,
            from_time=now,
            to_time=horizon,
        )

        conflicts = []
        for alloc in proposed:
            blocking = await self._find_conflicts(
                alloc.berth_id, alloc.start_time, alloc.end_time, exclude_id=alloc.id
            )
            if blocking:
                conflicts.append({
                    "proposed_allocation_id": str(alloc.id),
                    "blocking_allocation_id": str(blocking[0].id),
                    "berth_id":               str(alloc.berth_id),
                    "overlap_start":          alloc.start_time.isoformat(),
                    "overlap_end":            alloc.end_time.isoformat(),
                })
        return conflicts

    # ── Berth utilization KPI ─────────────────────────────────────────────────

    async def berth_utilization(self, hours_back: int = 24) -> dict:
        """
        Calculate berth utilization as (total_occupied_hours / available_berth_hours)
        over the past N hours.
        """
        since = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        berths = await self.list_berths()
        if not berths:
            return {"utilization_pct": 0.0, "berth_count": 0}

        total_berth_hours = len(berths) * hours_back
        occupied_hours = 0.0

        for berth in berths:
            allocations = await self.list_allocations(
                berth_id=berth.id,
                status=AllocationStatus.ACTIVE,
                from_time=since,
            )
            for a in allocations:
                start = max(a.start_time, since)
                end   = min(a.end_time, datetime.now(timezone.utc))
                if end > start:
                    occupied_hours += (end - start).total_seconds() / 3600

        utilization_pct = (occupied_hours / total_berth_hours * 100) if total_berth_hours else 0.0
        return {
            "utilization_pct": round(utilization_pct, 2),
            "berth_count": len(berths),
            "occupied_hours": round(occupied_hours, 2),
            "total_berth_hours": total_berth_hours,
        }
