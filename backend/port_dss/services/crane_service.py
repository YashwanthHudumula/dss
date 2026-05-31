"""
port_dss.services.crane_service
────────────────────────────────
Domain logic for crane status management, assignment tracking, and utilization KPIs.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import structlog

from port_dss.core.events import emit, Events
from port_dss.models import Crane, CraneAssignment, CraneStatus
from port_dss.schemas import CraneCreate, CraneStatusUpdate

log = structlog.get_logger(__name__)


class CraneService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Crane CRUD ────────────────────────────────────────────────────────────

    async def list_cranes(self, status: Optional[CraneStatus] = None) -> list[Crane]:
        q = select(Crane).options(selectinload(Crane.home_berth))
        if status:
            q = q.where(Crane.status == status)
        result = await self.db.execute(q.order_by(Crane.code))
        return list(result.scalars().all())

    async def get_crane(self, crane_id: uuid.UUID) -> Crane | None:
        return await self.db.get(Crane, crane_id)

    async def create_crane(self, data: CraneCreate) -> Crane:
        crane = Crane(**data.model_dump())
        self.db.add(crane)
        await self.db.flush()
        log.info("crane_created", crane_id=str(crane.id), code=crane.code)
        return crane

    async def update_status(
        self, crane_id: uuid.UUID, data: CraneStatusUpdate
    ) -> Crane | None:
        crane = await self.get_crane(crane_id)
        if not crane:
            return None
        old_status    = crane.status
        crane.status  = data.status
        await self.db.flush()

        await emit(Events.CRANE_STATUS_CHANGED, {
            "crane_id":   str(crane_id),
            "old_status": old_status,
            "new_status": data.status,
        })
        return crane

    # ── Assignment CRUD ───────────────────────────────────────────────────────

    async def create_assignment(
        self,
        crane_id:       uuid.UUID,
        allocation_id:  uuid.UUID,
        start_time:     datetime,
        end_time:       datetime,
        moves_assigned: int,
    ) -> CraneAssignment:
        assignment = CraneAssignment(
            crane_id=crane_id,
            allocation_id=allocation_id,
            start_time=start_time,
            end_time=end_time,
            moves_assigned=moves_assigned,
        )
        crane = await self.get_crane(crane_id)
        if crane:
            crane.status = CraneStatus.ASSIGNED

        self.db.add(assignment)
        await self.db.flush()

        await emit(Events.CRANE_ASSIGNED, {
            "crane_id":      str(crane_id),
            "allocation_id": str(allocation_id),
            "moves":         moves_assigned,
        })
        return assignment

    async def record_moves(
        self, assignment_id: uuid.UUID, moves_completed: int
    ) -> CraneAssignment | None:
        assignment = await self.db.get(CraneAssignment, assignment_id)
        if not assignment:
            return None
        assignment.moves_completed = moves_completed
        await self.db.flush()
        return assignment

    # ── Utilization KPIs ──────────────────────────────────────────────────────

    async def utilization_summary(self, hours_back: int = 24) -> dict:
        """
        Returns per-crane utilization and an aggregate utilization %.
        Utilization = time crane was in an active assignment / total available time.
        """
        since = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        cranes = await self.list_cranes()

        if not cranes:
            return {"utilization_pct": 0.0, "cranes": []}

        rows = []
        total_busy = 0.0
        total_avail = len(cranes) * hours_back

        for crane in cranes:
            q = select(CraneAssignment).where(
                and_(
                    CraneAssignment.crane_id == crane.id,
                    CraneAssignment.end_time  >= since,
                )
            )
            result = await self.db.execute(q)
            assignments = result.scalars().all()

            busy_hours = 0.0
            for a in assignments:
                start = max(a.start_time, since)
                end   = min(a.end_time, datetime.now(timezone.utc))
                if end > start:
                    busy_hours += (end - start).total_seconds() / 3600

            total_busy += busy_hours
            rows.append({
                "crane_id":         str(crane.id),
                "code":             crane.code,
                "crane_type":       crane.crane_type,
                "status":           crane.status,
                "moves_per_hour":   crane.moves_per_hour,
                "busy_hours":       round(busy_hours, 2),
                "utilization_pct":  round(busy_hours / hours_back * 100, 2),
            })

        return {
            "utilization_pct": round(total_busy / total_avail * 100, 2) if total_avail else 0.0,
            "cranes_active":   sum(1 for c in cranes if c.status == CraneStatus.ASSIGNED),
            "cranes_total":    len(cranes),
            "cranes":          rows,
        }

    async def available_cranes_for_berth(self, berth_id: uuid.UUID) -> list[Crane]:
        """Return cranes that are AVAILABLE and can reach the given berth."""
        berth_id_str = str(berth_id)
        q = select(Crane).where(Crane.status == CraneStatus.AVAILABLE)
        result = await self.db.execute(q)
        cranes = result.scalars().all()
        return [
            c for c in cranes
            if str(c.home_berth_id) == berth_id_str
            or berth_id_str in (c.reachable_berths or [])
        ]
