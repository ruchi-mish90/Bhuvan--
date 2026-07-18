from celery import Celery
from celery.schedules import crontab

from app.config.settings import settings

celery_app = Celery(
    "climate_platform",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.ingestion_tasks",
        "app.workers.tasks.alert_tasks",
        "app.workers.tasks.report_tasks",
        "app.workers.tasks.simulation_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.TIMEZONE,
    enable_utc=True,
    task_track_started=True,
    task_time_limit=15 * 60,
    task_soft_time_limit=10 * 60,
    worker_max_tasks_per_child=200,
)

# ---- Scheduled jobs (Celery beat) ----
celery_app.conf.beat_schedule = {
    "daily-nasa-power-ingestion": {
        "task": "app.workers.tasks.ingestion_tasks.ingest_all_districts_climate",
        "schedule": crontab(hour=2, minute=0),  # 02:00 daily
    },
    "hourly-alert-generation": {
        "task": "app.workers.tasks.alert_tasks.generate_alerts_from_forecasts",
        "schedule": crontab(minute=0),  # every hour
    },
    "six-hourly-forecast-refresh": {
        "task": "app.workers.tasks.ingestion_tasks.refresh_all_forecasts",
        "schedule": crontab(minute=0, hour="*/6"),
    },
}
