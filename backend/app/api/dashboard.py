from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.dashboard import DashboardAlertsOut, DashboardMetricsOut, DashboardOverviewOut
from app.schemas.disaster import DisasterDistrictRisk
from app.schemas.notification import AlertOut
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewOut)
async def get_overview(db: AsyncSession = Depends(get_db)) -> DashboardOverviewOut:
    service = DashboardService(db)
    data = await service.get_overview()

    highest_risk = [
        DisasterDistrictRisk(
            district_id=f.district_id,
            district_name="",  # populated via join in a future iteration; left blank intentionally
            state="",
            risk_score=f.risk_score,
            risk_level=f.risk_level,
            probability_pct=f.probability_pct,
        )
        for f in data["top_risk_forecasts"]
    ]

    metrics_data = await service.get_metrics()
    from app.schemas.dashboard import DashboardMetric

    metrics = [
        DashboardMetric(
            label="Avg. National Risk Score",
            value=metrics_data["avg_national_risk_score"],
            unit="score",
            change_pct=0.0,
            trend="flat",
        ),
        DashboardMetric(
            label="Active Alerts",
            value=metrics_data["active_alert_count"],
            unit="count",
            change_pct=0.0,
            trend="flat",
        ),
    ]

    return DashboardOverviewOut(
        total_districts_monitored=data["total_districts_monitored"],
        active_alerts_count=data["active_alerts_count"],
        highest_risk_districts=highest_risk,
        metrics=metrics,
    )


@router.get("/metrics", response_model=DashboardMetricsOut)
async def get_metrics(db: AsyncSession = Depends(get_db)) -> DashboardMetricsOut:
    service = DashboardService(db)
    metrics_data = await service.get_metrics()
    from app.schemas.dashboard import DashboardMetric

    return DashboardMetricsOut(
        metrics=[
            DashboardMetric(
                label="Avg. National Risk Score",
                value=metrics_data["avg_national_risk_score"],
                unit="score",
                change_pct=0.0,
                trend="flat",
            ),
            DashboardMetric(
                label="Active Alerts",
                value=metrics_data["active_alert_count"],
                unit="count",
                change_pct=0.0,
                trend="flat",
            ),
        ]
    )


@router.get("/alerts", response_model=DashboardAlertsOut)
async def get_dashboard_alerts(db: AsyncSession = Depends(get_db)) -> DashboardAlertsOut:
    service = DashboardService(db)
    alerts = await service.get_alerts()
    return DashboardAlertsOut(alerts=[AlertOut.model_validate(a) for a in alerts])
