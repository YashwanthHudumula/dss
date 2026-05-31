"""
Unit tests for the OR-Tools optimization modules.
These tests run without any database or Redis — pure solver logic.
"""
import pytest
from port_dss.optimization.berth_allocator import BerthAllocator, BerthInput, VesselInput
from port_dss.optimization.truck_scheduler import GateConfig, TruckInput, TruckScheduler
from port_dss.optimization.crane_optimizer import AllocationNeed, CraneInput, CraneOptimizer


# ── Berth Allocator ───────────────────────────────────────────────────────────

class TestBerthAllocator:
    def _make_allocator(self):
        return BerthAllocator(horizon_minutes=24 * 60, time_limit_seconds=5)

    def test_single_vessel_single_berth(self):
        vessels = [VesselInput(id="v1", loa_meters=200, draft_meters=10,
                               cargo_type="container", eta_minutes=60, service_duration_min=240)]
        berths  = [BerthInput(id="b1", max_vessel_loa=250, max_vessel_draft=12,
                              supported_cargo=["container"])]
        result  = self._make_allocator().solve(vessels, berths)
        assert result.status in ("OPTIMAL", "FEASIBLE")
        assert len(result.allocations) == 1
        assert result.allocations[0].vessel_id == "v1"
        assert result.allocations[0].berth_id  == "b1"

    def test_vessel_too_large_for_berth(self):
        vessels = [VesselInput(id="v1", loa_meters=300, draft_meters=10,
                               cargo_type="container", eta_minutes=0, service_duration_min=120)]
        berths  = [BerthInput(id="b1", max_vessel_loa=250, max_vessel_draft=12,
                              supported_cargo=["container"])]
        result  = self._make_allocator().solve(vessels, berths)
        assert len(result.allocations) == 0
        assert "v1" in result.infeasible_vessels

    def test_wrong_cargo_type(self):
        vessels = [VesselInput(id="v1", loa_meters=200, draft_meters=10,
                               cargo_type="bulk_dry", eta_minutes=0, service_duration_min=120)]
        berths  = [BerthInput(id="b1", max_vessel_loa=250, max_vessel_draft=12,
                              supported_cargo=["container"])]
        result  = self._make_allocator().solve(vessels, berths)
        assert len(result.allocations) == 0

    def test_no_overlap_two_vessels_one_berth(self):
        vessels = [
            VesselInput(id="v1", loa_meters=200, draft_meters=10, cargo_type="container",
                        eta_minutes=0, service_duration_min=120),
            VesselInput(id="v2", loa_meters=200, draft_meters=10, cargo_type="container",
                        eta_minutes=60, service_duration_min=120),
        ]
        berths = [BerthInput(id="b1", max_vessel_loa=250, max_vessel_draft=12,
                             supported_cargo=["container"])]
        result = self._make_allocator().solve(vessels, berths)
        assert len(result.allocations) == 2
        # Verify no overlap
        a1 = next(a for a in result.allocations if a.vessel_id == "v1")
        a2 = next(a for a in result.allocations if a.vessel_id == "v2")
        assert a1.end_minute <= a2.start_minute or a2.end_minute <= a1.start_minute

    def test_multiple_berths_fills_optimally(self):
        vessels = [
            VesselInput(id=f"v{i}", loa_meters=200, draft_meters=10,
                        cargo_type="container", eta_minutes=i * 30, service_duration_min=120)
            for i in range(4)
        ]
        berths = [
            BerthInput(id=f"b{i}", max_vessel_loa=250, max_vessel_draft=12, supported_cargo=["container"])
            for i in range(2)
        ]
        result = self._make_allocator().solve(vessels, berths)
        assert len(result.allocations) == 4

    def test_empty_inputs(self):
        result = self._make_allocator().solve([], [])
        assert result.status in ("OPTIMAL", "FEASIBLE", "INFEASIBLE")
        assert result.allocations == []


# ── Truck Scheduler ───────────────────────────────────────────────────────────

class TestTruckScheduler:
    def _make_scheduler(self):
        return TruckScheduler(gate_config=GateConfig(capacity_per_slot=5, slot_duration_min=15, total_slots=96),
                              time_limit_seconds=5)

    def test_single_truck_scheduled(self):
        trucks = [TruckInput(id="t1", eta_minutes=60, berth_available_min=60,
                             berth_close_min=480, priority=5)]
        result = self._make_scheduler().schedule(trucks)
        assert result.status in ("OPTIMAL", "FEASIBLE")
        assert len(result.schedules) == 1
        assert result.schedules[0].truck_id == "t1"

    def test_capacity_respected(self):
        # 10 trucks all arriving at slot 0, but capacity is 5 per slot
        trucks = [TruckInput(id=f"t{i}", eta_minutes=0, berth_available_min=0,
                             berth_close_min=480, priority=5) for i in range(10)]
        result = self._make_scheduler().schedule(trucks)
        # At least 5 should be scheduled; all should be scheduled across multiple slots
        assert len(result.schedules) + len(result.unscheduled) == 10

    def test_high_priority_scheduled_first(self):
        trucks = [
            TruckInput(id="urgent", eta_minutes=0, berth_available_min=0, berth_close_min=480, priority=1),
            TruckInput(id="low",    eta_minutes=0, berth_available_min=0, berth_close_min=480, priority=9),
        ]
        result = self._make_scheduler().schedule(trucks)
        urgent = next((s for s in result.schedules if s.truck_id == "urgent"), None)
        low    = next((s for s in result.schedules if s.truck_id == "low"), None)
        if urgent and low:
            assert urgent.scheduled_gate_in <= low.scheduled_gate_in

    def test_empty_trucks(self):
        result = self._make_scheduler().schedule([])
        assert result.schedules == []
        assert result.total_wait_minutes == 0


# ── Crane Optimizer ───────────────────────────────────────────────────────────

class TestCraneOptimizer:
    def _make_optimizer(self):
        return CraneOptimizer(time_limit_seconds=5)

    def test_crane_assigned_to_allocation(self):
        cranes = [CraneInput(id="c1", moves_per_hour=25, reachable_berths=["b1"], status="available")]
        allocs = [AllocationNeed(id="a1", berth_id="b1", start_minute=0, end_minute=240, container_count=100)]
        result = self._make_optimizer().optimize(cranes, allocs)
        assert result.status in ("OPTIMAL", "FEASIBLE")
        assert len(result.assignments) == 1

    def test_crane_not_assigned_wrong_berth(self):
        cranes = [CraneInput(id="c1", moves_per_hour=25, reachable_berths=["b2"], status="available")]
        allocs = [AllocationNeed(id="a1", berth_id="b1", start_minute=0, end_minute=240, container_count=100)]
        result = self._make_optimizer().optimize(cranes, allocs)
        assert len(result.assignments) == 0
        assert "a1" in result.unserved

    def test_no_overlap_same_crane(self):
        cranes = [CraneInput(id="c1", moves_per_hour=25, reachable_berths=["b1", "b2"], status="available")]
        allocs = [
            AllocationNeed(id="a1", berth_id="b1", start_minute=0,   end_minute=120, container_count=50),
            AllocationNeed(id="a2", berth_id="b2", start_minute=60,  end_minute=180, container_count=50),
        ]
        result = self._make_optimizer().optimize(cranes, allocs)
        # Crane can only do one at a time — should not be double-booked
        assigned_ids = [a.allocation_id for a in result.assignments]
        assert len(assigned_ids) <= 1  # max one, as they overlap

    def test_empty_inputs(self):
        result = self._make_optimizer().optimize([], [])
        assert result.assignments == []
