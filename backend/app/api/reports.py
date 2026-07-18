import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import CurrentUser, get_optional_user
from app.schemas.report import ReportGenerateRequest, ReportOut
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=list[ReportOut])
async def list_reports(db: AsyncSession = Depends(get_db)):
    from app.repositories.report_repository import ReportRepository

    reports = await ReportRepository(db).list_recent()
    return [ReportOut.model_validate(r) for r in reports]


@router.post("/generate", response_model=ReportOut, status_code=202)
async def generate_report(
    payload: ReportGenerateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser | None = Depends(get_optional_user),
):
    service = ReportService(db)
    report = await service.create_pending_report(
        title=payload.title,
        report_type=payload.report_type,
        district_id=payload.district_id,
        parameters=payload.parameters,
        file_format=payload.file_format,
        user_id=uuid.UUID(user.id) if user else None,
    )

    # Runs the actual PDF generation in-process, right after this response is
    # sent — no Celery worker/Redis broker required. (In a production
    # deployment with Celery actually running, you could swap this back to
    # generate_report_task.delay(str(report.id)) for true out-of-process
    # background work; both call the same underlying _generate_report logic.)
    from app.workers.tasks.report_tasks import _generate_report

    background_tasks.add_task(_generate_report, str(report.id))
    return ReportOut.model_validate(report)


@router.get("/download/{report_id}")
async def download_report(report_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    service = ReportService(db)
    report = await service.get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.status != "ready" or not report.file_url:
        raise HTTPException(status_code=409, detail=f"Report is not ready yet (status={report.status})")
    return RedirectResponse(url=report.file_url)
