"""
port_dss.api.v1.berths
────────────────────────
REST endpoints for berth management and allocation.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from port_dss.core.database import get_db
from port_dss.models import AllocationStatus
from port_dss.schemas import (
    AllocationCreate, AllocationRead, AllocationStatusUpdate,
    BerthCreate, BerthRead, BerthUpdate,
)
from port_dss.services.berth_service import BerthConflictError, BerthService

router = APIRouter(prefix="/berths", tags=["Berths"])


def get_service(db: AsyncSession = Depends(get_db)) -> BerthService:
    return BerthService(db)


# ── Berths ────────────────────────────────────────────────────────────────────

@router.get("", response_model=list[BerthRead])
async def list_berths(
    active_only: bool = True,
    svc: BerthService = Depends(get_service),
):
    return await svc.list_berths(active_only=active_only)


@router.post("", response_model=BerthRead, status_code=status.HTTP_201_CREATED)
async def create_berth(data: BerthCreate, svc: BerthService = Depends(get_service)):
    return await svc.create_berth(data)


@router.get("/{berth_id}", response_model=BerthRead)
async def get_berth(berth_id: UUID, svc: BerthService = Depends(get_service)):
    berth = await svc.get_berth(berth_id)
    if not berth:
        raise HTTPException(status_code=404, detail="Berth not found")
    return berth


@router.patch("/{berth_id}", response_model=BerthRead)
async def update_berth(
    berth_id: UUID, data: BerthUpdate, svc: BerthService = Depends(get_service)
):
    berth = await svc.update_berth(berth_id, data)
    if not berth:
        raise HTTPException(status_code=404, detail="Berth not found")
    return berth


@router.get("/{berth_id}/utilization")
async def berth_utilization(
    berth_id: UUID,
    hours_back: int = Query(default=24, ge=1, le=168),
    svc: BerthService = Depends(get_service),
):
    berth = await svc.get_berth(berth_id)
    if not berth:
        raise HTTPException(status_code=404, detail="Berth not found")
    return await svc.berth_utilization(hours_back=hours_back)


# ── Allocations ───────────────────────────────────────────────────────────────

@router.get("/allocations/all", response_model=list[AllocationRead])
async def list_allocations(
    berth_id:  Optional[UUID] = None,
    vessel_id: Optional[UUID] = None,
    status:    Optional[AllocationStatus] = None,
    svc: BerthService = Depends(get_service),
):
    return await svc.list_allocations(berth_id=berth_id, vessel_id=vessel_id, status=status)


@router.post("/allocations", response_model=AllocationRead, status_code=status.HTTP_201_CREATED)
async def create_allocation(
    data: AllocationCreate, svc: BerthService = Depends(get_service)
):
    try:
        return await svc.create_allocation(data)
    except BerthConflictError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicts with existing allocation {e.conflicting_id}",
        )


@router.get("/allocations/{allocation_id}", response_model=AllocationRead)
async def get_allocation(allocation_id: UUID, svc: BerthService = Depends(get_service)):
    alloc = await svc.get_allocation(allocation_id)
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
    return alloc


@router.patch("/allocations/{allocation_id}/status", response_model=AllocationRead)
async def update_allocation_status(
    allocation_id: UUID,
    data: AllocationStatusUpdate,
    svc: BerthService = Depends(get_service),
):
    alloc = await svc.update_allocation_status(allocation_id, data)
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
    return alloc


@router.delete("/allocations/{allocation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_allocation(allocation_id: UUID, svc: BerthService = Depends(get_service)):
    deleted = await svc.delete_allocation(allocation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Allocation not found")


@router.get("/allocations/conflicts/scan")
async def scan_conflicts(svc: BerthService = Depends(get_service)):
    """Scan upcoming 72 hours for allocation conflicts."""
    return await svc.detect_all_conflicts()
