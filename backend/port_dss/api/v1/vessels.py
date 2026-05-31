"""
port_dss.api.v1.vessels
─────────────────────────
REST endpoints for vessel management.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from port_dss.core.database import get_db
from port_dss.models import Vessel, VesselStatus
from port_dss.schemas import VesselCreate, VesselRead, VesselUpdate

router = APIRouter(prefix="/vessels", tags=["Vessels"])


@router.get("", response_model=list[VesselRead])
async def list_vessels(
    status: VesselStatus | None = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Vessel)
    if status:
        q = q.where(Vessel.status == status)
    result = await db.execute(q.order_by(Vessel.eta))
    return result.scalars().all()


@router.post("", response_model=VesselRead, status_code=status.HTTP_201_CREATED)
async def create_vessel(data: VesselCreate, db: AsyncSession = Depends(get_db)):
    vessel = Vessel(**data.model_dump())
    db.add(vessel)
    await db.flush()
    return vessel


@router.get("/{vessel_id}", response_model=VesselRead)
async def get_vessel(vessel_id: UUID, db: AsyncSession = Depends(get_db)):
    vessel = await db.get(Vessel, vessel_id)
    if not vessel:
        raise HTTPException(status_code=404, detail="Vessel not found")
    return vessel


@router.patch("/{vessel_id}", response_model=VesselRead)
async def update_vessel(
    vessel_id: UUID, data: VesselUpdate, db: AsyncSession = Depends(get_db)
):
    vessel = await db.get(Vessel, vessel_id)
    if not vessel:
        raise HTTPException(status_code=404, detail="Vessel not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(vessel, field, value)
    await db.flush()
    return vessel


@router.delete("/{vessel_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vessel(vessel_id: UUID, db: AsyncSession = Depends(get_db)):
    vessel = await db.get(Vessel, vessel_id)
    if not vessel:
        raise HTTPException(status_code=404, detail="Vessel not found")
    await db.delete(vessel)
