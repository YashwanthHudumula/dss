"""
port_dss.api.v1.schedule
──────────────────────────
REST endpoints for triggering optimization and retrieving schedule runs.
"""
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from port_dss.core.database import get_db
from port_dss.schemas import OptimizeRequest, ScheduleRunRead
from port_dss.services.schedule_service import ScheduleService

router = APIRouter(prefix="/schedule", tags=["Schedule"])


def get_service(db: AsyncSession = Depends(get_db)) -> ScheduleService:
    return ScheduleService(db)


@router.post("/optimize", response_model=ScheduleRunRead, summary="Trigger optimization run")
async def optimize(
    request: OptimizeRequest,
    background_tasks: BackgroundTasks,
    svc: ScheduleService = Depends(get_service),
):
    """
    Trigger a full berth + truck + crane optimization.
    - async_mode=true  → starts in background, result pushed via WebSocket
    - async_mode=false → runs synchronously, returns the completed ScheduleRun
    """
    if request.async_mode:
        # Create a pending run record and return immediately
        from port_dss.models import ScheduleRun, SolverStatus
        run = ScheduleRun(
            triggered_by=request.triggered_by,
            horizon_hours=request.horizon_hours,
            solver_status=SolverStatus.PENDING,
        )
        db: AsyncSession = svc.db
        db.add(run)
        await db.flush()
        background_tasks.add_task(_run_async, request, db)
        return run
    else:
        return await svc.run_optimization(request)


async def _run_async(request: OptimizeRequest, db: AsyncSession) -> None:
    """Background task wrapper."""
    svc = ScheduleService(db)
    try:
        await svc.run_optimization(request)
        await db.commit()
    except Exception:
        await db.rollback()


@router.get("/runs", response_model=list[ScheduleRunRead])
async def list_runs(limit: int = 20, svc: ScheduleService = Depends(get_service)):
    return await svc.list_runs(limit=limit)


@router.get("/runs/{run_id}", response_model=ScheduleRunRead)
async def get_run(run_id: UUID, svc: ScheduleService = Depends(get_service)):
    run = await svc.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Schedule run not found")
    return run


@router.get("/runs/{run_id}/explanation")
async def get_explanation(run_id: UUID, svc: ScheduleService = Depends(get_service)):
    """Returns the human-readable explanation for a schedule run."""
    run = await svc.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Schedule run not found")
    return run.explanation or {}
