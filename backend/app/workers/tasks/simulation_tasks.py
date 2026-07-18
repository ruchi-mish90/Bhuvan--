import asyncio
import json
import uuid

from app.core.database import AsyncSessionLocal
from app.core.logging import app_logger
from app.models.simulation import SimulationStatus
from app.repositories.simulation_repository import SimulationRepository
from app.services.simulation_engine import SimulationEngine
from app.workers.async_utils import run_async
from app.workers.celery_app import celery_app


async def _update_progress(simulation_id: uuid.UUID, pct: float, status: SimulationStatus) -> None:
    async with AsyncSessionLocal() as session:
        repo = SimulationRepository(session)
        sim = await repo.get(simulation_id)
        if sim:
            await repo.update(sim, progress_pct=pct, status=status)

    from app.websocket.redis_broadcaster import publish_notification

    await publish_notification(
        {
            "event": "simulation_progress",
            "data": {"simulation_id": str(simulation_id), "progress_pct": pct, "status": status.value},
        }
    )


async def _run_simulation(simulation_id: str) -> None:
    sim_uuid = uuid.UUID(simulation_id)
    async with AsyncSessionLocal() as session:
        repo = SimulationRepository(session)
        sim = await repo.get(sim_uuid)
        if not sim:
            app_logger.error(f"Simulation {simulation_id} not found")
            return
        parameters = json.loads(sim.parameters) if sim.parameters else {}
        disaster_type = sim.disaster_type.value
        district_id = sim.district_id

    await _update_progress(sim_uuid, 10.0, SimulationStatus.RUNNING)
    await asyncio.sleep(0.3)
    await _update_progress(sim_uuid, 35.0, SimulationStatus.RUNNING)

    try:
        # Fetching history + training/loading the model can take a moment on
        # a cold cache, so this is where most of the real work (and time)
        # happens -- unlike the old placeholder, this progress step actually
        # corresponds to real computation rather than a fixed sleep.
        async with AsyncSessionLocal() as session:
            engine = SimulationEngine(session)
            result = await engine.run_scenario(
                district_id=district_id,
                disaster_type=disaster_type,
                intensity=float(parameters.get("intensity", 0.5)),
                duration_hours=float(parameters.get("duration_hours", 24)),
            )

        await _update_progress(sim_uuid, 90.0, SimulationStatus.RUNNING)

        async with AsyncSessionLocal() as session:
            repo = SimulationRepository(session)
            sim = await repo.get(sim_uuid)
            await repo.update(
                sim, result=json.dumps(result), status=SimulationStatus.COMPLETED, progress_pct=100.0
            )

        from app.websocket.redis_broadcaster import publish_notification

        await publish_notification(
            {
                "event": "simulation_progress",
                "data": {"simulation_id": simulation_id, "progress_pct": 100.0, "status": "completed"},
            }
        )
    except Exception as exc:  # noqa: BLE001
        app_logger.error(f"Simulation {simulation_id} failed: {exc}")
        async with AsyncSessionLocal() as session:
            repo = SimulationRepository(session)
            sim = await repo.get(sim_uuid)
            if sim:
                await repo.update(sim, status=SimulationStatus.FAILED, error_message=str(exc))


@celery_app.task(name="app.workers.tasks.simulation_tasks.run_simulation_task")
def run_simulation_task(simulation_id: str) -> None:
    app_logger.info(f"Running simulation {simulation_id}")
    run_async(_run_simulation(simulation_id))
    app_logger.info(f"Simulation {simulation_id} finished")
