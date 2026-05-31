"""
port_dss.services.schedule_service
────────────────────────────────────
Orchestrates the full optimization pipeline:
  1. Load planning data from DB
  2. Run BerthAllocator  → berth assignments
  3. Run TruckScheduler  → gate time slots per truck
  4. Run CraneOptimizer  → crane assignments
  5. Persist results to DB
  6. Emit schedule-updated event (triggers WebSocket broadcast)
  7. Update Redis live state cache
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

import structlog

from port_dss.core.config import settings
from port_dss.core.events import emit, Events
from port_dss.core.redis import cache_set, LiveStateKeys
from port_dss.models import (
    AllocationStatus, BerthAllocation, Crane, CraneStatus, ScheduleRun,
    SolverStatus, Truck, TruckTrip, TripStatus, Vessel, VesselStatus, Berth,
)
from port_dss.optimization.berth_allocator import (
    BerthAllocator, BerthInput, VesselInput,
)
from port_dss.optimization.truck_scheduler import (
    GateConfig, TruckInput, TruckScheduler,
)
from port_dss.optimization.crane_optimizer import (
    AllocationNeed, CraneInput, CraneOptimizer,
)
from port_dss.schemas import OptimizeRequest

log = structlog.get_logger(__name__)


class ScheduleService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_optimization(self, request: OptimizeRequest) -> ScheduleRun:
        """
        Full optimization pipeline.  Creates a ScheduleRun record, runs all
        three solvers, persists the results, then fires domain events.
        """
        run = ScheduleRun(
            triggered_by=request.triggered_by,
            horizon_hours=request.horizon_hours,
            solver_status=SolverStatus.RUNNING,
        )
        self.db.add(run)
        await self.db.flush()

        log.info("optimization_start", run_id=str(run.id), horizon=request.horizon_hours)

        try:
            now    = datetime.now(timezone.utc)
            epoch  = now                              # planning epoch
            cutoff = now + timedelta(hours=request.horizon_hours)

            # ── Phase 1: Berth Allocation ─────────────────────────────────────
            vessel_inputs = await self._build_vessel_inputs(now, cutoff, epoch)
            berth_inputs  = await self._build_berth_inputs(now, cutoff, epoch)

            w_wait = request.w_truck_wait      or settings.OBJ_WEIGHT_TRUCK_WAIT
            w_idle = request.w_berth_idle      or settings.OBJ_WEIGHT_BERTH_IDLE
            w_thru = request.w_crane_throughput or settings.OBJ_WEIGHT_CRANE_THROUGHPUT

            berth_allocator = BerthAllocator(
                horizon_minutes=request.horizon_hours * 60,
                time_limit_seconds=settings.SOLVER_TIME_LIMIT_SECONDS,
                w_wait=w_wait,
                w_idle=w_idle,
                w_throughput=w_thru,
            )
            berth_result = berth_allocator.solve(vessel_inputs, berth_inputs)

            # Persist new PROPOSED allocations
            new_allocations: list[BerthAllocation] = []
            for out in berth_result.allocations:
                start = epoch + timedelta(minutes=out.start_minute)
                end   = epoch + timedelta(minutes=out.end_minute)
                alloc = BerthAllocation(
                    vessel_id=uuid.UUID(out.vessel_id),
                    berth_id=uuid.UUID(out.berth_id),
                    start_time=start,
                    end_time=end,
                    status=AllocationStatus.PROPOSED,
                    solver_score=out.solver_score,
                    schedule_run_id=run.id,
                    explanation=out.explanation,
                )
                self.db.add(alloc)
                new_allocations.append(alloc)

            await self.db.flush()

            # ── Phase 2: Truck Scheduling ─────────────────────────────────────
            truck_inputs = await self._build_truck_inputs(now, cutoff, epoch, new_allocations)

            truck_scheduler = TruckScheduler(
                gate_config=GateConfig(),
                time_limit_seconds=settings.SOLVER_TIME_LIMIT_SECONDS // 2,
            )
            truck_result = truck_scheduler.schedule(truck_inputs)

            # Update TruckTrip scheduled gate-in times
            trip_map = await self._get_trip_map_for_trucks(
                [uuid.UUID(t.id) for t in truck_inputs]
            )
            for sched in truck_result.schedules:
                if sched.truck_id in trip_map:
                    trip = trip_map[sched.truck_id]
                    trip.scheduled_gate_in = epoch + timedelta(minutes=sched.scheduled_gate_in)

            await self.db.flush()

            # ── Phase 3: Crane Optimization ───────────────────────────────────
            crane_inputs  = await self._build_crane_inputs()
            alloc_needs   = [
                AllocationNeed(
                    id=str(a.id),
                    berth_id=str(a.berth_id),
                    start_minute=int((a.start_time - epoch).total_seconds() // 60),
                    end_minute=int((a.end_time - epoch).total_seconds() // 60),
                    container_count=200,  # TODO: join with vessel TEU count
                )
                for a in new_allocations
            ]

            crane_opt    = CraneOptimizer(time_limit_seconds=settings.SOLVER_TIME_LIMIT_SECONDS // 2)
            crane_result = crane_opt.optimize(crane_inputs, alloc_needs)

            # ── Finalise ScheduleRun record ───────────────────────────────────
            total_time = (
                (berth_result.solve_time_seconds or 0)
                + (truck_result.solve_time_seconds or 0)
                + (crane_result.solve_time_sec or 0)
            )
            run.solver_status     = SolverStatus.OPTIMAL if berth_result.status == "OPTIMAL" else SolverStatus.FEASIBLE
            run.solve_time_seconds= round(total_time, 3)
            run.objective_value   = berth_result.objective_value
            run.explanation = {
                "berth":  berth_result.explanation,
                "truck":  {
                    "status":           truck_result.status,
                    "total_wait_min":   truck_result.total_wait_minutes,
                    "avg_wait_min":     truck_result.avg_wait_minutes,
                    "unscheduled":      truck_result.unscheduled,
                },
                "crane": {
                    "status":      crane_result.status,
                    "total_moves": crane_result.total_moves,
                    "unserved":    crane_result.unserved,
                },
            }
            run.solver_metadata = {
                "berth_allocations":     len(new_allocations),
                "trucks_scheduled":      len(truck_result.schedules),
                "crane_assignments":     len(crane_result.assignments),
                "infeasible_vessels":    berth_result.infeasible_vessels,
            }

            await self.db.flush()

            # ── Cache live state ──────────────────────────────────────────────
            await cache_set(LiveStateKeys.last_run_id(), str(run.id))

            # ── Emit event (WebSocket broadcast) ─────────────────────────────
            await emit(Events.SCHEDULE_OPTIMIZED, {
                "run_id":          str(run.id),
                "status":          run.solver_status,
                "allocations":     len(new_allocations),
                "objective_value": berth_result.objective_value,
            })

            log.info(
                "optimization_complete",
                run_id=str(run.id),
                status=run.solver_status,
                allocations=len(new_allocations),
                elapsed=total_time,
            )

        except Exception as exc:
            run.solver_status = SolverStatus.ERROR
            run.explanation   = {"error": str(exc)}
            log.exception("optimization_failed", run_id=str(run.id), error=str(exc))
            raise

        return run

    async def get_run(self, run_id: uuid.UUID) -> ScheduleRun | None:
        return await self.db.get(ScheduleRun, run_id)

    async def list_runs(self, limit: int = 20) -> list[ScheduleRun]:
        q = select(ScheduleRun).order_by(ScheduleRun.created_at.desc()).limit(limit)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    # ── Private data-loading helpers ──────────────────────────────────────────

    async def _build_vessel_inputs(
        self, now: datetime, cutoff: datetime, epoch: datetime
    ) -> list[VesselInput]:
        q = select(Vessel).where(
            and_(
                Vessel.status.in_([VesselStatus.EXPECTED, VesselStatus.ANCHORED]),
                Vessel.eta <= cutoff,
            )
        )
        result = await self.db.execute(q)
        vessels = result.scalars().all()

        inputs = []
        for v in vessels:
            eta_min = max(0, int((v.eta - epoch).total_seconds() // 60))
            # Estimate service duration from TEU count; default to 12 hours
            service_min = int((v.teu_capacity or 500) / 25 * 60)  # 25 moves/hr
            inputs.append(VesselInput(
                id=str(v.id),
                loa_meters=v.loa_meters,
                draft_meters=v.draft_meters,
                cargo_type=v.cargo_type,
                eta_minutes=eta_min,
                service_duration_min=max(60, min(service_min, 48 * 60)),
            ))
        return inputs

    async def _build_berth_inputs(
        self, now: datetime, cutoff: datetime, epoch: datetime
    ) -> list[BerthInput]:
        q = select(Berth).where(Berth.is_active == True)
        result = await self.db.execute(q)
        berths = result.scalars().all()

        # Load existing CONFIRMED / ACTIVE allocations as blocked windows
        alloc_q = select(BerthAllocation).where(
            and_(
                BerthAllocation.status.in_([
                    AllocationStatus.CONFIRMED, AllocationStatus.ACTIVE
                ]),
                BerthAllocation.end_time   >= now,
                BerthAllocation.start_time <= cutoff,
            )
        )
        alloc_result = await self.db.execute(alloc_q)
        existing = alloc_result.scalars().all()

        blocked: dict[str, list[tuple[int, int]]] = {}
        for a in existing:
            bid = str(a.berth_id)
            if bid not in blocked:
                blocked[bid] = []
            s = max(0, int((a.start_time - epoch).total_seconds() // 60))
            e = int((a.end_time - epoch).total_seconds() // 60)
            blocked[bid].append((s, e))

        return [
            BerthInput(
                id=str(b.id),
                max_vessel_loa=b.max_vessel_loa,
                max_vessel_draft=b.max_vessel_draft,
                supported_cargo=[c for c in (b.supported_cargo or [])],
                blocked_windows=blocked.get(str(b.id), []),
            )
            for b in berths
        ]

    async def _build_truck_inputs(
        self,
        now: datetime,
        cutoff: datetime,
        epoch: datetime,
        new_allocations: list[BerthAllocation],
    ) -> list[TruckInput]:
        q = select(TruckTrip).where(
            and_(
                TruckTrip.status == TripStatus.SCHEDULED,
                TruckTrip.allocation_id.in_([a.id for a in new_allocations]),
            )
        )
        result = await self.db.execute(q)
        trips  = result.scalars().all()

        alloc_by_id = {str(a.id): a for a in new_allocations}
        inputs: list[TruckInput] = []

        for trip in trips:
            alloc = alloc_by_id.get(str(trip.allocation_id))
            if not alloc:
                continue
            eta_min = max(0, int((now - epoch).total_seconds() // 60))
            berth_open = int((alloc.start_time - epoch).total_seconds() // 60)
            berth_close= int((alloc.end_time   - epoch).total_seconds() // 60)
            inputs.append(TruckInput(
                id=str(trip.truck_id),
                eta_minutes=eta_min,
                berth_available_min=berth_open,
                berth_close_min=berth_close,
                priority=trip.priority,
            ))
        return inputs

    async def _build_crane_inputs(self) -> list[CraneInput]:
        q = select(Crane).where(Crane.status == CraneStatus.AVAILABLE)
        result = await self.db.execute(q)
        cranes = result.scalars().all()
        return [
            CraneInput(
                id=str(c.id),
                moves_per_hour=c.moves_per_hour,
                reachable_berths=[str(c.home_berth_id)] + (c.reachable_berths or []),
                status=c.status,
            )
            for c in cranes
            if c.home_berth_id
        ]

    async def _get_trip_map_for_trucks(
        self, truck_ids: list[uuid.UUID]
    ) -> dict[str, TruckTrip]:
        if not truck_ids:
            return {}
        q = select(TruckTrip).where(
            and_(
                TruckTrip.truck_id.in_(truck_ids),
                TruckTrip.status == TripStatus.SCHEDULED,
            )
        )
        result = await self.db.execute(q)
        trips  = result.scalars().all()
        return {str(t.truck_id): t for t in trips}
