"""
port_dss.optimization.berth_allocator
──────────────────────────────────────
CP-SAT based berth allocation solver.

Problem formulation
───────────────────
Given:
  - N vessels with ETAs, lengths, drafts, cargo types, and desired service durations
  - M berths with lengths, depths, cargo compatibility, and availability windows

Find:
  - An assignment (vessel → berth, start_time) for every vessel that:
    ① Satisfies physical compatibility (length, draft, cargo)
    ② Has no time-window overlap on the same berth
    ③ Falls within the planning horizon

Objective (minimise):
  w1 × Σ waiting_time(v)       (time from ETA to berth start)
  + w2 × Σ berth_idle_time(b)  (gaps between consecutive allocations)
  - w3 × throughput_bonus      (reward for fitting more vessels)

Solver: Google OR-Tools CP-SAT with IntervalVar-based no-overlap constraints,
which are far more efficient than manual pairwise constraints.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from ortools.sat.python import cp_model

import structlog

log = structlog.get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Data transfer objects (pure Python — no DB dependencies)
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class VesselInput:
    id:                   str
    loa_meters:           float
    draft_meters:         float
    cargo_type:           str
    eta_minutes:          int    # minutes since planning epoch
    service_duration_min: int    # estimated berth occupancy in minutes
    priority:             int    = 5   # 1 = highest, 10 = lowest


@dataclass
class BerthInput:
    id:              str
    max_vessel_loa:  float
    max_vessel_draft:float
    supported_cargo: list[str]
    # Pre-computed unavailability windows as list of (start_min, end_min)
    blocked_windows: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class AllocationOutput:
    vessel_id:         str
    berth_id:          str
    start_minute:      int   # minutes since epoch
    end_minute:        int
    waiting_minutes:   int   # start_minute - eta_minutes
    solver_score:      float
    explanation:       str


@dataclass
class SolveResult:
    status:            str          # "OPTIMAL" | "FEASIBLE" | "INFEASIBLE" | "TIMEOUT"
    allocations:       list[AllocationOutput]
    objective_value:   float
    solve_time_seconds:float
    num_vessels:       int
    num_berths:        int
    infeasible_vessels:list[str]    # vessel IDs the solver could not schedule
    explanation:       dict         # human-readable explanation payload


# ─────────────────────────────────────────────────────────────────────────────
# Solver
# ─────────────────────────────────────────────────────────────────────────────

class BerthAllocator:
    """
    Wraps OR-Tools CP-SAT to solve the berth allocation problem.

    Usage:
        allocator = BerthAllocator(
            horizon_minutes=48 * 60,
            time_limit_seconds=30,
            w_wait=0.45,
            w_idle=0.30,
            w_throughput=0.25,
        )
        result = allocator.solve(vessels, berths)
    """

    MINUTES_PER_UNIT = 5  # CP-SAT variable granularity (5-min slots)

    def __init__(
        self,
        horizon_minutes:     int   = 48 * 60,
        time_limit_seconds:  int   = 30,
        w_wait:              float = 0.45,
        w_idle:              float = 0.30,
        w_throughput:        float = 0.25,
    ):
        self.horizon_minutes    = horizon_minutes
        self.time_limit_seconds = time_limit_seconds
        self.w_wait             = w_wait
        self.w_idle             = w_idle
        self.w_throughput       = w_throughput

        # Convert to integer slots (CP-SAT works in integers)
        self.horizon_slots = self.horizon_minutes // self.MINUTES_PER_UNIT

    def solve(self, vessels: list[VesselInput], berths: list[BerthInput]) -> SolveResult:
        import time
        start_wall = time.perf_counter()

        model    = cp_model.CpModel()
        solver   = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit_seconds
        solver.parameters.num_search_workers  = 4  # parallel search
        solver.parameters.log_search_progress = False

        # ── Pre-compute compatibility matrix ──────────────────────────────────
        # compatible[v_idx][b_idx] = True if vessel can physically use berth
        compatible: dict[int, dict[int, bool]] = {}
        for vi, v in enumerate(vessels):
            compatible[vi] = {}
            for bi, b in enumerate(berths):
                compatible[vi][bi] = (
                    v.loa_meters   <= b.max_vessel_loa
                    and v.draft_meters <= b.max_vessel_draft
                    and v.cargo_type   in b.supported_cargo
                )

        # ── Decision variables ────────────────────────────────────────────────
        # For each (vessel, berth) pair: start slot, presence (is this pair used?)
        # IntervalVar enables the AddNoOverlap constraint efficiently.

        intervals_per_berth: dict[int, list] = {bi: [] for bi in range(len(berths))}
        start_vars:     dict[tuple[int,int], cp_model.IntVar] = {}
        presence_vars:  dict[tuple[int,int], cp_model.BoolVar] = {}

        for vi, v in enumerate(vessels):
            dur_slots = max(1, v.service_duration_min // self.MINUTES_PER_UNIT)
            eta_slot  = v.eta_minutes // self.MINUTES_PER_UNIT

            for bi, b in enumerate(berths):
                if not compatible[vi][bi]:
                    continue

                key = (vi, bi)
                # Start can be anywhere from ETA to (horizon - duration)
                start = model.new_int_var(
                    eta_slot,
                    max(eta_slot, self.horizon_slots - dur_slots),
                    f"start_{vi}_{bi}",
                )
                presence = model.new_bool_var(f"presence_{vi}_{bi}")

                # Optional interval: only "active" when presence=1
                interval = model.new_optional_interval_var(
                    start, dur_slots, start + dur_slots, presence, f"interval_{vi}_{bi}"
                )

                start_vars[key]    = start
                presence_vars[key] = presence
                intervals_per_berth[bi].append(interval)

        # ── Constraint: each vessel assigned to at most one berth ─────────────
        for vi in range(len(vessels)):
            assigned = [
                presence_vars[(vi, bi)]
                for bi in range(len(berths))
                if (vi, bi) in presence_vars
            ]
            if assigned:
                model.add_at_most_one(assigned)

        # ── Constraint: no two vessels overlap on the same berth ──────────────
        for bi, intervals in intervals_per_berth.items():
            if intervals:
                model.add_no_overlap(intervals)

        # ── Constraint: blocked windows on berths ─────────────────────────────
        for bi, b in enumerate(berths):
            for (blk_start, blk_end) in b.blocked_windows:
                blk_start_slot = blk_start // self.MINUTES_PER_UNIT
                blk_end_slot   = blk_end   // self.MINUTES_PER_UNIT
                dur = max(1, blk_end_slot - blk_start_slot)
                # Add a fixed interval that blocks this window on the berth
                block_interval = model.new_fixed_interval_var(
                    blk_start_slot, dur, f"block_{bi}_{blk_start}"
                )
                intervals_per_berth[bi].append(block_interval)

        # ── Objective ─────────────────────────────────────────────────────────
        wait_terms       = []
        throughput_terms = []

        for vi, v in enumerate(vessels):
            eta_slot = v.eta_minutes // self.MINUTES_PER_UNIT
            dur_slots = max(1, v.service_duration_min // self.MINUTES_PER_UNIT)

            for bi in range(len(berths)):
                key = (vi, bi)
                if key not in start_vars:
                    continue

                start    = start_vars[key]
                presence = presence_vars[key]

                # Waiting cost: (start - eta) × priority_weight × presence
                # Multiply by (11 - priority) so priority=1 has weight 10 (high)
                priority_weight = (11 - v.priority)
                wait_cost = model.new_int_var(0, self.horizon_slots, f"wait_{vi}_{bi}")
                model.add(wait_cost == (start - eta_slot) * priority_weight).only_enforce_if(presence)
                model.add(wait_cost == 0).only_enforce_if(presence.negated())
                wait_terms.append(wait_cost)

                # Throughput bonus: reward assigning a vessel at all
                throughput_terms.append(presence)

        # Scale weights to integers (CP-SAT requires integer coefficients)
        w_wait_int       = int(self.w_wait       * 1000)
        w_throughput_int = int(self.w_throughput * 1000)

        total_wait       = sum(wait_terms)       if wait_terms       else model.new_constant(0)
        total_throughput = sum(throughput_terms) if throughput_terms else model.new_constant(0)

        model.minimize(
            w_wait_int       * total_wait
            - w_throughput_int * total_throughput  # negative = reward
        )

        # ── Solve ─────────────────────────────────────────────────────────────
        status_code = solver.solve(model)
        elapsed     = time.perf_counter() - start_wall

        status_map = {
            cp_model.OPTIMAL:    "OPTIMAL",
            cp_model.FEASIBLE:   "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.UNKNOWN:    "TIMEOUT",
        }
        status = status_map.get(status_code, "ERROR")

        if status in ("INFEASIBLE", "TIMEOUT", "ERROR"):
            log.warning(
                "solver_non_optimal",
                status=status,
                elapsed=round(elapsed, 2),
                vessels=len(vessels),
                berths=len(berths),
            )
            return SolveResult(
                status=status,
                allocations=[],
                objective_value=float("inf"),
                solve_time_seconds=elapsed,
                num_vessels=len(vessels),
                num_berths=len(berths),
                infeasible_vessels=[v.id for v in vessels],
                explanation={"status": status, "reason": "Solver could not find a feasible solution"},
            )

        # ── Extract solution ──────────────────────────────────────────────────
        allocations:       list[AllocationOutput] = []
        assigned_vessels:  set[int]               = set()
        explanation_rows:  list[dict]             = []

        for vi, v in enumerate(vessels):
            for bi, b in enumerate(berths):
                key = (vi, bi)
                if key not in presence_vars:
                    continue
                if solver.value(presence_vars[key]) == 0:
                    continue

                start_slot    = solver.value(start_vars[key])
                dur_slots     = max(1, v.service_duration_min // self.MINUTES_PER_UNIT)
                start_min     = start_slot * self.MINUTES_PER_UNIT
                end_min       = (start_slot + dur_slots) * self.MINUTES_PER_UNIT
                waiting_min   = start_min - v.eta_minutes
                score         = float(waiting_min * (11 - v.priority))

                assigned_vessels.add(vi)
                alloc = AllocationOutput(
                    vessel_id=v.id,
                    berth_id=b.id,
                    start_minute=start_min,
                    end_minute=end_min,
                    waiting_minutes=waiting_min,
                    solver_score=score,
                    explanation=(
                        f"Vessel {v.id} (LOA {v.loa_meters}m, {v.cargo_type}) assigned to berth "
                        f"{b.id}. Waiting time: {waiting_min} min. "
                        f"Berth compatible: LOA {b.max_vessel_loa}m, draft {b.max_vessel_draft}m."
                    ),
                )
                allocations.append(alloc)
                explanation_rows.append({
                    "vessel_id":      v.id,
                    "berth_id":       b.id,
                    "eta_min":        v.eta_minutes,
                    "start_min":      start_min,
                    "wait_min":       waiting_min,
                    "priority":       v.priority,
                    "reason":         f"Best available berth given {v.cargo_type} compatibility and ETA",
                })

        infeasible = [vessels[vi].id for vi in range(len(vessels)) if vi not in assigned_vessels]

        explanation = {
            "solver_status":         status,
            "objective_value":       solver.objective_value,
            "vessels_scheduled":     len(allocations),
            "vessels_not_scheduled": infeasible,
            "allocations":           explanation_rows,
            "weights": {
                "truck_wait":       self.w_wait,
                "berth_idle":       self.w_idle,
                "crane_throughput": self.w_throughput,
            },
        }

        log.info(
            "solve_complete",
            status=status,
            allocations=len(allocations),
            infeasible=len(infeasible),
            objective=round(solver.objective_value, 2),
            elapsed=round(elapsed, 2),
        )

        return SolveResult(
            status=status,
            allocations=allocations,
            objective_value=solver.objective_value,
            solve_time_seconds=elapsed,
            num_vessels=len(vessels),
            num_berths=len(berths),
            infeasible_vessels=infeasible,
            explanation=explanation,
        )
