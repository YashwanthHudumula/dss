"""
port_dss.optimization.truck_scheduler
──────────────────────────────────────
Truck gate sequencing optimiser.

Problem:
  - G gate slots available per time bucket (e.g. 10 trucks/15-min window)
  - T trucks arriving in a planning horizon, each with:
      • ETA at gate (earliest gate-in)
      • Allocation (which berth, when berth is available)
      • Priority (1=urgent, 10=low)
      • Container count (service time proxy)

Goal: assign each truck to a gate slot that:
  ① Minimises total waiting time (weighted by priority)
  ② Respects gate capacity limits
  ③ Aligns truck arrival with berth availability (no truck waiting for closed berth)
  ④ Sequences high-priority trucks first within each time window

Approach: CP-SAT assignment problem with interval-based gate capacity constraints.
For large fleets (>500 trucks) we fall back to a greedy priority-queue heuristic
that runs in O(T log T) and is described at the end of this module.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import heapq
import time

from ortools.sat.python import cp_model
import structlog

log = structlog.get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# DTOs
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class TruckInput:
    id:                   str
    eta_minutes:          int          # earliest gate-in (minutes since epoch)
    berth_available_min:  int          # berth opens for this truck's allocation
    berth_close_min:      int          # berth closes (vessel departs)
    priority:             int          = 5   # 1=highest, 10=lowest
    service_minutes:      int          = 20  # estimated in-yard service time


@dataclass
class GateConfig:
    capacity_per_slot: int = 10        # max trucks processed per time slot
    slot_duration_min: int = 15        # duration of one capacity bucket
    total_slots:       int = 96        # 24-hour horizon at 15-min buckets


@dataclass
class TruckScheduleOutput:
    truck_id:           str
    scheduled_gate_in:  int   # minutes since epoch
    slot_index:         int
    wait_minutes:       int   # scheduled_gate_in - eta_minutes
    explanation:        str


@dataclass
class TruckScheduleResult:
    status:             str
    schedules:          list[TruckScheduleOutput]
    unscheduled:        list[str]
    total_wait_minutes: int
    avg_wait_minutes:   float
    solve_time_seconds: float


# ─────────────────────────────────────────────────────────────────────────────
# CP-SAT Scheduler (exact, for ≤ 200 trucks)
# ─────────────────────────────────────────────────────────────────────────────

class TruckScheduler:
    """
    Assigns trucks to gate time slots using CP-SAT.
    Falls back to greedy heuristic for large instances.
    """

    CP_SAT_LIMIT = 200  # trucks above this threshold → greedy

    def __init__(
        self,
        gate_config:         GateConfig = GateConfig(),
        time_limit_seconds:  int        = 20,
    ):
        self.gate       = gate_config
        self.time_limit = time_limit_seconds

    def schedule(self, trucks: list[TruckInput]) -> TruckScheduleResult:
        if not trucks:
            return TruckScheduleResult(
                status="OPTIMAL", schedules=[], unscheduled=[],
                total_wait_minutes=0, avg_wait_minutes=0.0, solve_time_seconds=0.0,
            )

        if len(trucks) > self.CP_SAT_LIMIT:
            log.info("truck_scheduler_fallback_greedy", count=len(trucks))
            return self._greedy_schedule(trucks)

        return self._cpsat_schedule(trucks)

    # ── CP-SAT exact solver ────────────────────────────────────────────────

    def _cpsat_schedule(self, trucks: list[TruckInput]) -> TruckScheduleResult:
        t0    = time.perf_counter()
        model = cp_model.CpModel()
        solver= cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit

        S = self.gate.total_slots
        D = self.gate.slot_duration_min

        # slot_var[i] = slot index assigned to truck i
        slot_vars     : list[cp_model.IntVar] = []
        presence_vars : list[cp_model.BoolVar] = []

        for ti, truck in enumerate(trucks):
            # Earliest slot this truck can arrive
            earliest_slot = truck.eta_minutes // D
            # Latest useful slot: berth must still be open
            latest_slot   = min(S - 1, truck.berth_close_min // D - 1)
            # Berth-open constraint: truck must arrive after berth opens
            berth_open_slot = truck.berth_available_min // D

            earliest_slot = max(earliest_slot, berth_open_slot)

            if earliest_slot > latest_slot:
                # Infeasible for this truck; mark as unschedulable
                slot_vars.append(model.new_constant(0))
                pv = model.new_bool_var(f"p_{ti}")
                model.add_bool_and([pv.negated()])  # force False
                presence_vars.append(pv)
                continue

            sv = model.new_int_var(earliest_slot, latest_slot, f"slot_{ti}")
            pv = model.new_bool_var(f"p_{ti}")
            slot_vars.append(sv)
            presence_vars.append(pv)

        # Gate capacity constraint: in each slot, count assigned trucks ≤ capacity
        for s in range(S):
            in_slot = []
            for ti in range(len(trucks)):
                is_in_slot = model.new_bool_var(f"in_{ti}_{s}")
                model.add(slot_vars[ti] == s).only_enforce_if(is_in_slot)
                model.add(slot_vars[ti] != s).only_enforce_if(is_in_slot.negated())
                # Only counts if truck is scheduled
                both = model.new_bool_var(f"both_{ti}_{s}")
                model.add_bool_and([presence_vars[ti], is_in_slot]).only_enforce_if(both)
                model.add_bool_or([presence_vars[ti].negated(), is_in_slot.negated()]).only_enforce_if(both.negated())
                in_slot.append(both)
            model.add(sum(in_slot) <= self.gate.capacity_per_slot)

        # Objective: minimise weighted wait time
        wait_terms = []
        for ti, truck in enumerate(trucks):
            eta_slot = truck.eta_minutes // D
            wait     = model.new_int_var(0, S, f"wait_{ti}")
            priority_w = (11 - truck.priority)
            model.add(wait == (slot_vars[ti] - eta_slot) * priority_w).only_enforce_if(presence_vars[ti])
            model.add(wait == 0).only_enforce_if(presence_vars[ti].negated())
            wait_terms.append(wait)

        model.minimize(sum(wait_terms))

        status_code = solver.solve(model)
        elapsed     = time.perf_counter() - t0

        status_map = {
            cp_model.OPTIMAL:  "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
        }
        status = status_map.get(status_code, "TIMEOUT")

        schedules: list[TruckScheduleOutput] = []
        unscheduled: list[str] = []

        for ti, truck in enumerate(trucks):
            if solver.value(presence_vars[ti]) == 0:
                unscheduled.append(truck.id)
                continue
            slot         = solver.value(slot_vars[ti])
            sched_min    = slot * D
            wait_min     = max(0, sched_min - truck.eta_minutes)
            schedules.append(TruckScheduleOutput(
                truck_id=truck.id,
                scheduled_gate_in=sched_min,
                slot_index=slot,
                wait_minutes=wait_min,
                explanation=(
                    f"Slot {slot} ({sched_min} min). "
                    f"Wait: {wait_min} min. Priority: {truck.priority}. "
                    f"Berth window: [{truck.berth_available_min}, {truck.berth_close_min}] min."
                ),
            ))

        total_wait = sum(s.wait_minutes for s in schedules)
        avg_wait   = total_wait / len(schedules) if schedules else 0.0

        return TruckScheduleResult(
            status=status,
            schedules=schedules,
            unscheduled=unscheduled,
            total_wait_minutes=total_wait,
            avg_wait_minutes=round(avg_wait, 2),
            solve_time_seconds=round(elapsed, 3),
        )

    # ── Greedy priority-queue fallback ─────────────────────────────────────

    def _greedy_schedule(self, trucks: list[TruckInput]) -> TruckScheduleResult:
        """
        O(T log T) greedy scheduler.
        Sorts trucks by (priority ASC, eta ASC), fills slots in order.
        Respects capacity limits by tracking slot fill counts.
        """
        t0 = time.perf_counter()
        D  = self.gate.slot_duration_min
        S  = self.gate.total_slots
        slot_counts: dict[int, int] = {}

        # Priority heap: (priority, eta_slot, truck_idx)
        heap = []
        for ti, truck in enumerate(trucks):
            earliest_slot   = max(truck.eta_minutes // D, truck.berth_available_min // D)
            latest_slot     = min(S - 1, truck.berth_close_min // D - 1)
            heapq.heappush(heap, (truck.priority, earliest_slot, ti, earliest_slot, latest_slot))

        schedules:   list[TruckScheduleOutput] = []
        unscheduled: list[str]                 = []

        while heap:
            priority, _, ti, earliest, latest = heapq.heappop(heap)
            truck = trucks[ti]

            assigned = False
            for slot in range(earliest, latest + 1):
                if slot_counts.get(slot, 0) < self.gate.capacity_per_slot:
                    slot_counts[slot] = slot_counts.get(slot, 0) + 1
                    sched_min  = slot * D
                    wait_min   = max(0, sched_min - truck.eta_minutes)
                    schedules.append(TruckScheduleOutput(
                        truck_id=truck.id,
                        scheduled_gate_in=sched_min,
                        slot_index=slot,
                        wait_minutes=wait_min,
                        explanation=f"Greedy assignment: slot {slot}, wait {wait_min} min.",
                    ))
                    assigned = True
                    break

            if not assigned:
                unscheduled.append(truck.id)

        elapsed    = time.perf_counter() - t0
        total_wait = sum(s.wait_minutes for s in schedules)
        avg_wait   = total_wait / len(schedules) if schedules else 0.0

        return TruckScheduleResult(
            status="FEASIBLE",
            schedules=schedules,
            unscheduled=unscheduled,
            total_wait_minutes=total_wait,
            avg_wait_minutes=round(avg_wait, 2),
            solve_time_seconds=round(elapsed, 3),
        )
