"""
port_dss.optimization.crane_optimizer
──────────────────────────────────────
Crane-to-berth-allocation assignment optimiser.

Problem:
  - K cranes, each with moves_per_hour, berths it can reach, current status
  - A active berth allocations needing cranes, each with:
      • container count (= work units)
      • time window [start, end]
      • berth ID (crane must be able to reach this berth)

Goal: assign cranes to allocations such that:
  ① Total container throughput (moves completed within window) is maximised
  ② No crane is double-booked for overlapping allocations
  ③ Physical reach constraints are respected

Approach: CP-SAT assignment with interval-based no-overlap per crane.
The objective maximises total assigned moves.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import time

from ortools.sat.python import cp_model
import structlog

log = structlog.get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# DTOs
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class CraneInput:
    id:              str
    moves_per_hour:  int
    reachable_berths:list[str]   # list of berth IDs
    status:          str         # "available" | "assigned" | "maintenance"


@dataclass
class AllocationNeed:
    id:            str           # allocation (vessel-berth booking) ID
    berth_id:      str
    start_minute:  int           # planning-epoch minutes
    end_minute:    int
    container_count:int


@dataclass
class CraneAssignmentOutput:
    crane_id:       str
    allocation_id:  str
    start_minute:   int
    end_minute:     int
    moves_assigned: int
    explanation:    str


@dataclass
class CraneOptResult:
    status:         str
    assignments:    list[CraneAssignmentOutput]
    unserved:       list[str]    # allocation IDs that got no crane
    total_moves:    int
    solve_time_sec: float


# ─────────────────────────────────────────────────────────────────────────────
# Optimiser
# ─────────────────────────────────────────────────────────────────────────────

class CraneOptimizer:
    MINUTES_PER_SLOT = 5

    def __init__(self, time_limit_seconds: int = 15):
        self.time_limit = time_limit_seconds

    def optimize(
        self,
        cranes:      list[CraneInput],
        allocations: list[AllocationNeed],
    ) -> CraneOptResult:
        if not cranes or not allocations:
            return CraneOptResult(
                status="OPTIMAL", assignments=[], unserved=[a.id for a in allocations],
                total_moves=0, solve_time_sec=0.0,
            )

        t0     = time.perf_counter()
        model  = cp_model.CpModel()
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit

        S = self.MINUTES_PER_SLOT

        # presence[ci][ai] = 1 if crane ci is assigned to allocation ai
        presence: dict[tuple[int,int], cp_model.BoolVar] = {}
        intervals_per_crane: dict[int, list] = {ci: [] for ci in range(len(cranes))}

        for ci, crane in enumerate(cranes):
            if crane.status not in ("available",):
                continue  # skip unavailable cranes

            for ai, alloc in enumerate(allocations):
                # Check physical reach
                if alloc.berth_id not in crane.reachable_berths:
                    continue

                key = (ci, ai)
                pv  = model.new_bool_var(f"p_{ci}_{ai}")
                presence[key] = pv

                start_slot = alloc.start_minute // S
                dur_slots  = max(1, (alloc.end_minute - alloc.start_minute) // S)

                interval = model.new_optional_interval_var(
                    start_slot, dur_slots, start_slot + dur_slots,
                    pv, f"iv_{ci}_{ai}",
                )
                intervals_per_crane[ci].append(interval)

        # No-overlap per crane
        for ci, intervals in intervals_per_crane.items():
            if intervals:
                model.add_no_overlap(intervals)

        # Each allocation can have multiple cranes (up to berth.max_cranes),
        # but for simplicity here cap at min(available_cranes, 3)
        # — a more sophisticated model would track per-berth limits.
        for ai, alloc in enumerate(allocations):
            assigned = [presence[(ci, ai)] for ci in range(len(cranes)) if (ci, ai) in presence]
            if assigned:
                # At most 3 cranes per allocation simultaneously
                model.add(sum(assigned) <= 3)

        # Objective: maximise total container moves
        # moves = min(capacity, container_count) for each (crane, allocation) pair
        move_vars: list[cp_model.IntVar] = []
        for ci, crane in enumerate(cranes):
            for ai, alloc in enumerate(allocations):
                key = (ci, ai)
                if key not in presence:
                    continue
                # How many moves can this crane complete in the allocation window?
                window_hours  = (alloc.end_minute - alloc.start_minute) / 60
                crane_capacity= int(crane.moves_per_hour * window_hours)
                moves         = min(crane_capacity, alloc.container_count)

                mv = model.new_int_var(0, moves, f"mv_{ci}_{ai}")
                model.add(mv == moves).only_enforce_if(presence[key])
                model.add(mv == 0).only_enforce_if(presence[key].negated())
                move_vars.append(mv)

        model.maximize(sum(move_vars))

        status_code = solver.solve(model)
        elapsed     = time.perf_counter() - t0

        status_map  = {
            cp_model.OPTIMAL:  "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
        }
        status = status_map.get(status_code, "TIMEOUT")

        assignments: list[CraneAssignmentOutput] = []
        served_alloc_ids: set[str] = set()

        for ci, crane in enumerate(cranes):
            for ai, alloc in enumerate(allocations):
                key = (ci, ai)
                if key not in presence:
                    continue
                if solver.value(presence[key]) == 0:
                    continue

                window_hours  = (alloc.end_minute - alloc.start_minute) / 60
                crane_cap     = int(crane.moves_per_hour * window_hours)
                moves         = min(crane_cap, alloc.container_count)

                served_alloc_ids.add(alloc.id)
                assignments.append(CraneAssignmentOutput(
                    crane_id=crane.id,
                    allocation_id=alloc.id,
                    start_minute=alloc.start_minute,
                    end_minute=alloc.end_minute,
                    moves_assigned=moves,
                    explanation=(
                        f"Crane {crane.id} ({crane.moves_per_hour} moves/hr) assigned to "
                        f"allocation {alloc.id} for {int(window_hours*60)} min. "
                        f"Estimated {moves} container moves."
                    ),
                ))

        unserved  = [a.id for a in allocations if a.id not in served_alloc_ids]
        total_mvs = sum(a.moves_assigned for a in assignments)

        log.info(
            "crane_opt_complete",
            status=status,
            assignments=len(assignments),
            unserved=len(unserved),
            total_moves=total_mvs,
            elapsed=round(elapsed, 2),
        )

        return CraneOptResult(
            status=status,
            assignments=assignments,
            unserved=unserved,
            total_moves=total_mvs,
            solve_time_sec=round(elapsed, 3),
        )
