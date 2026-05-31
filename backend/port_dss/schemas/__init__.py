"""
port_dss.schemas
────────────────
Pydantic v2 schemas for API request validation and response serialisation.
Separated from ORM models to keep the API contract independent of storage.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from port_dss.models import (
    AllocationStatus, CargoType, CraneStatus, CraneType,
    SolverStatus, TripStatus, TruckStatus, VesselStatus,
)


# ─────────────────────────────────────────────────────────────────────────────
# Shared base
# ─────────────────────────────────────────────────────────────────────────────

class APIModel(BaseModel):
    """Base model: orm_mode + UTC-aware datetimes."""
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# ─────────────────────────────────────────────────────────────────────────────
# Vessel schemas
# ─────────────────────────────────────────────────────────────────────────────

class VesselCreate(APIModel):
    imo_number:    str           = Field(..., min_length=7, max_length=10, examples=["9321483"])
    name:          str           = Field(..., max_length=120)
    flag:          Optional[str] = Field(None, max_length=3)
    loa_meters:    float         = Field(..., gt=0, le=500)
    beam_meters:   float         = Field(..., gt=0, le=80)
    draft_meters:  float         = Field(..., gt=0, le=25)
    cargo_type:    CargoType
    teu_capacity:  Optional[int] = None
    gross_tonnage: Optional[float] = None
    eta:           datetime
    etd:           Optional[datetime] = None
    agent_name:    Optional[str] = None
    notes:         Optional[str] = None


class VesselUpdate(APIModel):
    name:          Optional[str] = None
    eta:           Optional[datetime] = None
    etd:           Optional[datetime] = None
    status:        Optional[VesselStatus] = None
    notes:         Optional[str] = None


class VesselRead(VesselCreate):
    id:         uuid.UUID
    status:     VesselStatus
    created_at: datetime
    updated_at: datetime


# ─────────────────────────────────────────────────────────────────────────────
# Berth schemas
# ─────────────────────────────────────────────────────────────────────────────

class BerthCreate(APIModel):
    code:             str          = Field(..., max_length=20)
    name:             str          = Field(..., max_length=120)
    length_meters:    float        = Field(..., gt=0)
    depth_meters:     float        = Field(..., gt=0)
    max_vessel_loa:   float        = Field(..., gt=0)
    max_vessel_draft: float        = Field(..., gt=0)
    supported_cargo:  list[CargoType]
    max_cranes:       int          = Field(default=2, ge=0, le=10)
    latitude:         Optional[float] = None
    longitude:        Optional[float] = None


class BerthUpdate(APIModel):
    name:             Optional[str]   = None
    depth_meters:     Optional[float] = None
    supported_cargo:  Optional[list[CargoType]] = None
    max_cranes:       Optional[int]   = None
    is_active:        Optional[bool]  = None


class BerthRead(BerthCreate):
    id:         uuid.UUID
    is_active:  bool
    created_at: datetime
    updated_at: datetime


# ─────────────────────────────────────────────────────────────────────────────
# Allocation schemas
# ─────────────────────────────────────────────────────────────────────────────

class AllocationCreate(APIModel):
    vessel_id:  uuid.UUID
    berth_id:   uuid.UUID
    start_time: datetime
    end_time:   datetime

    @field_validator("end_time")
    @classmethod
    def end_after_start(cls, v, info):
        if "start_time" in info.data and v <= info.data["start_time"]:
            raise ValueError("end_time must be after start_time")
        return v


class AllocationRead(AllocationCreate):
    id:              uuid.UUID
    status:          AllocationStatus
    solver_score:    Optional[float]
    explanation:     Optional[str]
    schedule_run_id: Optional[uuid.UUID]
    created_at:      datetime
    updated_at:      datetime


class AllocationStatusUpdate(APIModel):
    status: AllocationStatus


# ─────────────────────────────────────────────────────────────────────────────
# Crane schemas
# ─────────────────────────────────────────────────────────────────────────────

class CraneCreate(APIModel):
    code:             str       = Field(..., max_length=20)
    name:             str       = Field(..., max_length=80)
    crane_type:       CraneType
    home_berth_id:    Optional[uuid.UUID] = None
    reachable_berths: list[str] = Field(default_factory=list)
    moves_per_hour:   int       = Field(default=25, ge=1, le=100)


class CraneRead(CraneCreate):
    id:               uuid.UUID
    status:           CraneStatus
    last_maintenance: Optional[datetime]
    created_at:       datetime
    updated_at:       datetime


class CraneStatusUpdate(APIModel):
    status: CraneStatus


# ─────────────────────────────────────────────────────────────────────────────
# Truck schemas
# ─────────────────────────────────────────────────────────────────────────────

class TruckCreate(APIModel):
    license_plate:      str            = Field(..., max_length=20)
    carrier_name:       str            = Field(..., max_length=120)
    driver_name:        Optional[str]  = None
    weight_capacity_kg: int            = Field(default=30000, gt=0)
    rfid_tag:           Optional[str]  = None


class TruckRead(TruckCreate):
    id:         uuid.UUID
    status:     TruckStatus
    created_at: datetime
    updated_at: datetime


# ─────────────────────────────────────────────────────────────────────────────
# TruckTrip schemas
# ─────────────────────────────────────────────────────────────────────────────

class TripCreate(APIModel):
    truck_id:          uuid.UUID
    allocation_id:     Optional[uuid.UUID] = None
    scheduled_gate_in: Optional[datetime]  = None
    container_ids:     list[str]           = Field(default_factory=list)
    priority:          int                 = Field(default=5, ge=1, le=10)


class TripGateEvent(APIModel):
    """Used when a truck passes through a gate sensor."""
    rfid_tag:   Optional[str] = None
    truck_id:   Optional[uuid.UUID] = None  # fallback if no RFID
    event_time: datetime


class TripRead(TripCreate):
    id:                   uuid.UUID
    status:               TripStatus
    actual_gate_in:       Optional[datetime]
    actual_gate_out:      Optional[datetime]
    actual_wait_minutes:  Optional[int]
    created_at:           datetime
    updated_at:           datetime


# ─────────────────────────────────────────────────────────────────────────────
# Schedule / Optimizer schemas
# ─────────────────────────────────────────────────────────────────────────────

class OptimizeRequest(APIModel):
    """Trigger a full optimization run."""
    horizon_hours:      int   = Field(default=48, ge=1, le=168)
    triggered_by:       str   = Field(default="api", max_length=80)
    # If True, solver runs in background and result is pushed via WS
    async_mode:         bool  = True
    # Override global weights for this run
    w_truck_wait:       Optional[float] = None
    w_berth_idle:       Optional[float] = None
    w_crane_throughput: Optional[float] = None


class ScheduleRunRead(APIModel):
    id:                   uuid.UUID
    triggered_by:         str
    solver_status:        SolverStatus
    horizon_hours:        int
    solve_time_seconds:   Optional[float]
    objective_value:      Optional[float]
    explanation:          Optional[dict]
    solver_metadata:      Optional[dict]
    created_at:           datetime
    updated_at:           datetime


# ─────────────────────────────────────────────────────────────────────────────
# KPI / Dashboard schemas
# ─────────────────────────────────────────────────────────────────────────────

class KPISnapshot(APIModel):
    """Live KPI payload broadcast via WebSocket and stored in Redis."""
    timestamp:               datetime
    active_vessels:          int
    berth_utilization_pct:   float
    trucks_in_queue:         int
    avg_truck_wait_minutes:  float
    cranes_active:           int
    crane_utilization_pct:   float
    containers_moved_today:  int
    pending_conflicts:       int


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket message envelope
# ─────────────────────────────────────────────────────────────────────────────

class WSMessage(APIModel):
    event:   str
    payload: Any
