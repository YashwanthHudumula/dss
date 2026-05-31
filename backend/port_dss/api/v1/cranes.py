"""
port_dss.api.v1.cranes
────────────────────────
REST endpoints for crane management and utilization.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from port_dss.core.database import get_db
from port_dss.models import CraneStatus
from port_dss.schemas import CraneCreate, CraneRead, CraneStatusUpdate
from port_dss.services.crane_service import CraneService

router = APIRouter(prefix="/cranes", tags=["Cranes"])


def get_service(db: AsyncSession = Depends(get_db)) -> CraneService:
    return CraneService(db)


@router.get("", response_model=list[CraneRead])
async def list_cranes(
    status: Optional[CraneStatus] = None,
    svc: CraneService = Depends(get_service),
):
    return await svc.list_cranes(status=status)


@router.post("", response_model=CraneRead, status_code=status.HTTP_201_CREATED)
async def create_crane(data: CraneCreate, svc: CraneService = Depends(get_service)):
    return await svc.create_crane(data)


@router.get("/utilization", summary="Crane utilization summary")
async def crane_utilization(
    hours_back: int = Query(default=24, ge=1, le=168),
    svc: CraneService = Depends(get_service),
):
    return await svc.utilization_summary(hours_back=hours_back)


@router.get("/{crane_id}", response_model=CraneRead)
async def get_crane(crane_id: UUID, svc: CraneService = Depends(get_service)):
    crane = await svc.get_crane(crane_id)
    if not crane:
        raise HTTPException(status_code=404, detail="Crane not found")
    return crane


@router.patch("/{crane_id}/status", response_model=CraneRead)
async def update_crane_status(
    crane_id: UUID,
    data: CraneStatusUpdate,
    svc: CraneService = Depends(get_service),
):
    crane = await svc.update_status(crane_id, data)
    if not crane:
        raise HTTPException(status_code=404, detail="Crane not found")
    return crane


@router.get("/{crane_id}/available-for/{berth_id}")
async def available_cranes_for_berth(
    berth_id: UUID,
    svc: CraneService = Depends(get_service),
):
    return await svc.available_cranes_for_berth(berth_id)
