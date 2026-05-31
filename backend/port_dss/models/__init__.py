"""
port_dss.models
───────────────
SQLAlchemy 2.0 ORM models using the Mapped / mapped_column API.
All models live in a single module so Alembic's autogenerate can discover
them by importing this one file.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from port_dss.core.database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Enumerations
# ─────────────────────────────────────────────────────────────────────────────

class VesselStatus(str, enum.Enum):
    EXPECTED   = "expected"    # ETA in the future
    ANCHORED   = "anchored"    # arrived, waiting for berth
    BERTHED    = "berthed"     # at berth, being worked
    DEPARTED   = "departed"    # left the port
    CANCELLED  = "cancelled"


class CargoType(str, enum.Enum):
    CONTAINER  = "container"
    BULK_DRY   = "bulk_dry"
    BULK_LIQUID= "bulk_liquid"
    RO_RO      = "ro_ro"
    GENERAL    = "general"


class AllocationStatus(str, enum.Enum):
    PROPOSED   = "proposed"    # solver output, not yet confirmed
    CONFIRMED  = "confirmed"   # operator approved
    ACTIVE     = "active"      # vessel is currently at berth
    COMPLETED  = "completed"
    CANCELLED  = "cancelled"


class TruckStatus(str, enum.Enum):
    AVAILABLE  = "available"
    QUEUED     = "queued"
    AT_GATE    = "at_gate"
    IN_YARD    = "in_yard"
    DEPARTED   = "departed"


class TripStatus(str, enum.Enum):
    SCHEDULED  = "scheduled"
    GATE_IN    = "gate_in"
    IN_PROGRESS= "in_progress"
    GATE_OUT   = "gate_out"
    COMPLETED  = "completed"
    CANCELLED  = "cancelled"


class CraneType(str, enum.Enum):
    STS        = "sts"         # ship-to-shore gantry
    RTG        = "rtg"         # rubber-tyred gantry
    REACH_STACKER = "reach_stacker"
    MOBILE     = "mobile"


class CraneStatus(str, enum.Enum):
    AVAILABLE  = "available"
    ASSIGNED   = "assigned"
    MAINTENANCE= "maintenance"
    BREAKDOWN  = "breakdown"


class SolverStatus(str, enum.Enum):
    PENDING    = "pending"
    RUNNING    = "running"
    OPTIMAL    = "optimal"
    FEASIBLE   = "feasible"
    INFEASIBLE = "infeasible"
    TIMEOUT    = "timeout"
    ERROR      = "error"


# ─────────────────────────────────────────────────────────────────────────────
# Mixins
# ─────────────────────────────────────────────────────────────────────────────

class TimestampMixin:
    """Adds created_at / updated_at to any model."""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDPrimaryKey:
    """UUID primary key with server-side default."""
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Vessel
# ─────────────────────────────────────────────────────────────────────────────

class Vessel(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "vessels"

    imo_number:        Mapped[str]            = mapped_column(String(10), unique=True, nullable=False)
    name:              Mapped[str]            = mapped_column(String(120), nullable=False)
    flag:              Mapped[Optional[str]]  = mapped_column(String(3))       # ISO 3166-1 alpha-3
    loa_meters:        Mapped[float]          = mapped_column(Float, nullable=False)  # length overall
    beam_meters:       Mapped[float]          = mapped_column(Float, nullable=False)
    draft_meters:      Mapped[float]          = mapped_column(Float, nullable=False)
    cargo_type:        Mapped[CargoType]      = mapped_column(Enum(CargoType, values_callable=lambda x: [e.value for e in x]), nullable=False)
    teu_capacity:      Mapped[Optional[int]]  = mapped_column(Integer)         # for container vessels
    gross_tonnage:     Mapped[Optional[float]]= mapped_column(Float)
    eta:               Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)
    etd:               Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status:            Mapped[VesselStatus]   = mapped_column(
        Enum(VesselStatus, values_callable=lambda x: [e.value for e in x]), default=VesselStatus.EXPECTED, nullable=False
    )
    agent_name:        Mapped[Optional[str]]  = mapped_column(String(120))
    notes:             Mapped[Optional[str]]  = mapped_column(Text)

    # ── Relationships ─────────────────────────────────────────────────────────
    allocations: Mapped[list["BerthAllocation"]] = relationship(
        back_populates="vessel", cascade="all, delete-orphan"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Berth
# ─────────────────────────────────────────────────────────────────────────────

class Berth(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "berths"

    code:              Mapped[str]            = mapped_column(String(20), unique=True, nullable=False)
    name:              Mapped[str]            = mapped_column(String(120), nullable=False)
    length_meters:     Mapped[float]          = mapped_column(Float, nullable=False)
    depth_meters:      Mapped[float]          = mapped_column(Float, nullable=False)
    max_vessel_loa:    Mapped[float]          = mapped_column(Float, nullable=False)
    max_vessel_draft:  Mapped[float]          = mapped_column(Float, nullable=False)
    # JSON array of CargoType strings the berth can handle
    supported_cargo:   Mapped[list]           = mapped_column(JSON, nullable=False, default=list)
    max_cranes:        Mapped[int]            = mapped_column(Integer, nullable=False, default=2)
    is_active:         Mapped[bool]           = mapped_column(Boolean, default=True, nullable=False)
    latitude:          Mapped[Optional[float]]= mapped_column(Float)
    longitude:         Mapped[Optional[float]]= mapped_column(Float)

    # ── Relationships ─────────────────────────────────────────────────────────
    allocations: Mapped[list["BerthAllocation"]] = relationship(
        back_populates="berth", cascade="all, delete-orphan"
    )
    cranes: Mapped[list["Crane"]] = relationship(back_populates="home_berth")


# ─────────────────────────────────────────────────────────────────────────────
# BerthAllocation
# ─────────────────────────────────────────────────────────────────────────────

class BerthAllocation(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "berth_allocations"
    __table_args__ = (
        # Prevent double-booking a berth at the same time
        UniqueConstraint("berth_id", "start_time", name="uq_berth_start"),
    )

    vessel_id:         Mapped[uuid.UUID]      = mapped_column(
        UUID(as_uuid=True), ForeignKey("vessels.id", ondelete="CASCADE"), nullable=False
    )
    berth_id:          Mapped[uuid.UUID]      = mapped_column(
        UUID(as_uuid=True), ForeignKey("berths.id", ondelete="CASCADE"), nullable=False
    )
    start_time:        Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)
    end_time:          Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)
    status:            Mapped[AllocationStatus] = mapped_column(
        Enum(AllocationStatus, values_callable=lambda x: [e.value for e in x]), default=AllocationStatus.PROPOSED, nullable=False
    )
    # Objective score assigned by the solver (lower is better)
    solver_score:      Mapped[Optional[float]]= mapped_column(Float)
    # FK to the ScheduleRun that produced this allocation
    schedule_run_id:   Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("schedule_runs.id", ondelete="SET NULL")
    )
    # Human-readable reason for this allocation
    explanation:       Mapped[Optional[str]]  = mapped_column(Text)

    # ── Relationships ─────────────────────────────────────────────────────────
    vessel:          Mapped["Vessel"]               = relationship(back_populates="allocations")
    berth:           Mapped["Berth"]                = relationship(back_populates="allocations")
    crane_assignments: Mapped[list["CraneAssignment"]] = relationship(
        back_populates="allocation", cascade="all, delete-orphan"
    )
    truck_trips:     Mapped[list["TruckTrip"]]      = relationship(back_populates="allocation")
    schedule_run:    Mapped[Optional["ScheduleRun"]]= relationship(back_populates="allocations")


# ─────────────────────────────────────────────────────────────────────────────
# Crane
# ─────────────────────────────────────────────────────────────────────────────

class Crane(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "cranes"

    code:              Mapped[str]            = mapped_column(String(20), unique=True, nullable=False)
    name:              Mapped[str]            = mapped_column(String(80), nullable=False)
    crane_type:        Mapped[CraneType]      = mapped_column(Enum(CraneType, values_callable=lambda x: [e.value for e in x]), nullable=False)
    home_berth_id:     Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("berths.id", ondelete="SET NULL")
    )
    # Berths this crane can physically reach (JSON array of berth IDs)
    reachable_berths:  Mapped[list]           = mapped_column(JSON, default=list)
    moves_per_hour:    Mapped[int]            = mapped_column(Integer, nullable=False, default=25)
    status:            Mapped[CraneStatus]    = mapped_column(
        Enum(CraneStatus, values_callable=lambda x: [e.value for e in x]), default=CraneStatus.AVAILABLE, nullable=False
    )
    last_maintenance:  Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # ── Relationships ─────────────────────────────────────────────────────────
    home_berth:   Mapped[Optional["Berth"]]        = relationship(back_populates="cranes")
    assignments:  Mapped[list["CraneAssignment"]]  = relationship(
        back_populates="crane", cascade="all, delete-orphan"
    )


# ─────────────────────────────────────────────────────────────────────────────
# CraneAssignment
# ─────────────────────────────────────────────────────────────────────────────

class CraneAssignment(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "crane_assignments"

    crane_id:          Mapped[uuid.UUID]      = mapped_column(
        UUID(as_uuid=True), ForeignKey("cranes.id", ondelete="CASCADE"), nullable=False
    )
    allocation_id:     Mapped[uuid.UUID]      = mapped_column(
        UUID(as_uuid=True), ForeignKey("berth_allocations.id", ondelete="CASCADE"), nullable=False
    )
    start_time:        Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)
    end_time:          Mapped[datetime]       = mapped_column(DateTime(timezone=True), nullable=False)
    moves_assigned:    Mapped[int]            = mapped_column(Integer, nullable=False, default=0)
    moves_completed:   Mapped[int]            = mapped_column(Integer, nullable=False, default=0)

    # ── Relationships ─────────────────────────────────────────────────────────
    crane:      Mapped["Crane"]              = relationship(back_populates="assignments")
    allocation: Mapped["BerthAllocation"]   = relationship(back_populates="crane_assignments")


# ─────────────────────────────────────────────────────────────────────────────
# Truck
# ─────────────────────────────────────────────────────────────────────────────

class Truck(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "trucks"

    license_plate:     Mapped[str]            = mapped_column(String(20), unique=True, nullable=False)
    carrier_name:      Mapped[str]            = mapped_column(String(120), nullable=False)
    driver_name:       Mapped[Optional[str]]  = mapped_column(String(120))
    weight_capacity_kg:Mapped[int]            = mapped_column(Integer, nullable=False, default=30000)
    status:            Mapped[TruckStatus]    = mapped_column(
        Enum(TruckStatus, values_callable=lambda x: [e.value for e in x]), default=TruckStatus.AVAILABLE, nullable=False
    )
    rfid_tag:          Mapped[Optional[str]]  = mapped_column(String(64), unique=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    trips: Mapped[list["TruckTrip"]] = relationship(
        back_populates="truck", cascade="all, delete-orphan"
    )


# ─────────────────────────────────────────────────────────────────────────────
# TruckTrip
# ─────────────────────────────────────────────────────────────────────────────

class TruckTrip(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "truck_trips"

    truck_id:          Mapped[uuid.UUID]      = mapped_column(
        UUID(as_uuid=True), ForeignKey("trucks.id", ondelete="CASCADE"), nullable=False
    )
    allocation_id:     Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("berth_allocations.id", ondelete="SET NULL")
    )
    # Scheduled gate-in time (from optimizer)
    scheduled_gate_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Actual timestamps
    actual_gate_in:    Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    actual_gate_out:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status:            Mapped[TripStatus]     = mapped_column(
        Enum(TripStatus, values_callable=lambda x: [e.value for e in x]), default=TripStatus.SCHEDULED, nullable=False
    )
    # JSON array of container IDs being picked up or dropped off
    container_ids:     Mapped[list]           = mapped_column(JSON, default=list)
    priority:          Mapped[int]            = mapped_column(Integer, nullable=False, default=5)  # 1=urgent,10=low
    # Minutes the truck actually waited at gate beyond scheduled slot
    actual_wait_minutes: Mapped[Optional[int]] = mapped_column(Integer)

    # ── Relationships ─────────────────────────────────────────────────────────
    truck:      Mapped["Truck"]                      = relationship(back_populates="trips")
    allocation: Mapped[Optional["BerthAllocation"]]  = relationship(back_populates="truck_trips")


# ─────────────────────────────────────────────────────────────────────────────
# ScheduleRun  — one row per optimization invocation
# ─────────────────────────────────────────────────────────────────────────────

class ScheduleRun(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "schedule_runs"

    triggered_by:      Mapped[str]            = mapped_column(String(80), nullable=False)
    solver_status:     Mapped[SolverStatus]   = mapped_column(
        Enum(SolverStatus, values_callable=lambda x: [e.value for e in x]), default=SolverStatus.PENDING, nullable=False
    )
    horizon_hours:     Mapped[int]            = mapped_column(Integer, nullable=False)
    solve_time_seconds:Mapped[Optional[float]]= mapped_column(Float)
    objective_value:   Mapped[Optional[float]]= mapped_column(Float)
    # Full explanation payload stored as JSON for the explainability panel
    explanation:       Mapped[Optional[dict]] = mapped_column(JSON)
    # Solver metadata (variable counts, branch count, etc.)
    solver_metadata:   Mapped[Optional[dict]] = mapped_column(JSON)

    # ── Relationships ─────────────────────────────────────────────────────────
    allocations: Mapped[list["BerthAllocation"]] = relationship(back_populates="schedule_run")