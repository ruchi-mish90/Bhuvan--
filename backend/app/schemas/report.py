import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel

from app.models.report import ReportStatus, ReportType
from app.schemas.common import ORMModel


class ReportGenerateRequest(BaseModel):
    title: str
    report_type: ReportType = ReportType.CUSTOM
    district_id: Optional[uuid.UUID] = None
    parameters: Dict[str, Any] = {}
    file_format: str = "pdf"


class ReportOut(ORMModel):
    id: uuid.UUID
    title: str
    report_type: ReportType
    status: ReportStatus
    file_url: Optional[str] = None
    file_format: str
