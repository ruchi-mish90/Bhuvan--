import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import CurrentUser, get_optional_user
from app.schemas.simulation import QuickFloodRequest, QuickFloodResponse, SimulationOut, SimulationRunRequest
from app.services.flood_physics import FloodScenarioInputs, compute_flood_scenario
from app.services.simulation_service import SimulationService

router = APIRouter(prefix="/simulation", tags=["Simulation"])


@router.post("/quick-flood", response_model=QuickFloodResponse)
async def quick_flood_scenario(payload: QuickFloodRequest):
    """
    Manual Parameters mode: instant, synchronous, deterministic recalculation
    for Simulation Lab's live sliders (Rainfall/Temperature/River Level/
    Population Density/Humidity/Land Cover). Deliberately NOT async-DB-backed
    and NOT queued like /run -- no database write, no background task, just a
    pure in-memory calculation (see app.services.flood_physics), so it's fast
    enough to call on every slider tick. Distinct from /run, which drives the
    existing district-based ML scenario mode and is untouched.
    """
    result = compute_flood_scenario(
        FloodScenarioInputs(
            rainfall_mm=payload.rainfall_mm,
            temperature_c=payload.temperature_c,
            river_level_m=payload.river_level_m,
            population_density_per_km2=payload.population_density_per_km2,
            humidity_pct=payload.humidity_pct,
            land_cover=payload.land_cover,
            area_km2=payload.area_km2,
        )
    )
    return QuickFloodResponse(**result)


def _to_out(sim) -> SimulationOut:
    return SimulationOut(
        id=sim.id,
        district_id=sim.district_id,
        disaster_type=sim.disaster_type,
        status=sim.status,
        progress_pct=sim.progress_pct,
        result=json.loads(sim.result) if sim.result else None,
        error_message=sim.error_message,
    )


@router.post("/run", response_model=SimulationOut, status_code=202)
async def run_simulation(
    payload: SimulationRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser | None = Depends(get_optional_user),
):
    service = SimulationService(db)
    sim = await service.create_simulation(
        district_id=payload.district_id,
        disaster_type=payload.disaster_type,
        parameters=payload.parameters,
        user_id=uuid.UUID(user.id) if user else None,
    )

    # Runs in-process after the response is sent, no Celery/Redis required.
    # (Swap to run_simulation_task.delay(str(sim.id)) if/when a real Celery
    # worker is deployed — both paths call the same _run_simulation logic.)
    from app.workers.tasks.simulation_tasks import _run_simulation

    background_tasks.add_task(_run_simulation, str(sim.id))
    return _to_out(sim)


@router.get("/{simulation_id}", response_model=SimulationOut)
async def get_simulation(simulation_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    service = SimulationService(db)
    sim = await service.get_simulation(simulation_id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return _to_out(sim)
