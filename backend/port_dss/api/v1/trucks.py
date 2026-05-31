"""
port_dss.api.v1.trucks
────────────────────────
REST endpoints for truck management, trip creation, and gate event processing.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from port_dss.core.database import get_db
from port_dss.models import TripStatus, TruckStatus
from port_dss.schemas import TripCreate, TripGateEvent, TripRead, TruckCreate, TruckRead
from port_dss.services.truck_service import TruckService

router = APIRouter(prefix="/trucks", tags=["Trucks"])


def get_service(db: AsyncSession = Depends(get_db)) -> TruckService:
    return TruckService(db)


# ── Trucks ────────────────────────────────────────────────────────────────────

@router.get("", response_model=list[TruckRead])
async def list_trucks(
    status: Optional[TruckStatus] = None,
    svc: TruckService = Depends(get_service),
):
    return await svc.list_trucks(status=status)


@router.post("", response_model=TruckRead, status_code=status.HTTP_201_CREATED)
async def create_truck(data: TruckCreate, svc: TruckService = Depends(get_service)):
    return await svc.create_truck(data)


@router.get("/queue", summary="Live truck queue snapshot")
async def truck_queue(svc: TruckService = Depends(get_service)):
    """Returns live queue state: trucks waiting, priorities, and wait times."""
    return await svc.get_queue_snapshot()


@router.get("/{truck_id}", response_model=TruckRead)
async def get_truck(truck_id: UUID, svc: TruckService = Depends(get_service)):
    truck = await svc.get_truck(truck_id)
    if not truck:
        raise HTTPException(status_code=404, detail="Truck not found")
    return truck


# ── Trips ─────────────────────────────────────────────────────────────────────

@router.get("/trips/all", response_model=list[TripRead])
async def list_trips(
    truck_id:      Optional[UUID]       = None,
    status:        Optional[TripStatus] = None,
    allocation_id: Optional[UUID]       = None,
    svc: TruckService = Depends(get_service),
):
    return await svc.list_trips(truck_id=truck_id, status=status, allocation_id=allocation_id)


@router.post("/trips", response_model=TripRead, status_code=status.HTTP_201_CREATED)
async def create_trip(data: TripCreate, svc: TruckService = Depends(get_service)):
    return await svc.create_trip(data)


# ── Gate events ───────────────────────────────────────────────────────────────

@router.post("/gate/in", response_model=TripRead, summary="Truck enters gate")
async def gate_in(event: TripGateEvent, svc: TruckService = Depends(get_service)):
    """
    Called by the gate sensor system when a truck enters the port.
    Identifies the truck by RFID tag or truck_id, advances trip status.
    """
    trip = await svc.process_gate_in(event)
    if not trip:
        raise HTTPException(status_code=404, detail="No scheduled trip found for this truck")
    return trip


@router.post("/gate/out", response_model=TripRead, summary="Truck exits gate")
async def gate_out(event: TripGateEvent, svc: TruckService = Depends(get_service)):
    """Called by the exit gate sensor. Closes the trip and frees the truck."""
    trip = await svc.process_gate_out(event)
    if not trip:
        raise HTTPException(status_code=404, detail="No active trip found for this truck")
    return trip
