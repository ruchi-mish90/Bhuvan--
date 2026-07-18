import io
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import app_logger
from app.core.supabase_client import upload_file_to_storage
from app.models.report import Report, ReportStatus, ReportType
from app.repositories.report_repository import ReportRepository


class ReportService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.report_repo = ReportRepository(session)

    async def create_pending_report(
        self,
        title: str,
        report_type: ReportType,
        district_id: Optional[uuid.UUID],
        parameters: Dict[str, Any],
        file_format: str,
        user_id: Optional[uuid.UUID] = None,
    ) -> Report:
        report = await self.report_repo.create(
            title=title,
            report_type=report_type,
            district_id=district_id,
            parameters=json.dumps(parameters),
            file_format=file_format,
            status=ReportStatus.PENDING,
            user_id=user_id,
        )
        return report

    async def get_report(self, report_id: uuid.UUID) -> Optional[Report]:
        return await self.report_repo.get(report_id)

    @staticmethod
    def render_pdf(title: str, sections: Dict[str, Any]) -> bytes:
        """Builds a simple, clean PDF report from a title + dict of sections."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
        story.append(
            Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"])
        )
        story.append(Spacer(1, 20))

        for section_title, content in sections.items():
            story.append(Paragraph(section_title, styles["Heading2"]))
            story.append(Spacer(1, 8))
            if isinstance(content, list) and content and isinstance(content[0], dict):
                headers = list(content[0].keys())
                rows = [headers] + [[str(row.get(h, "")) for h in headers] for row in content]
                table = Table(rows, repeatRows=1)
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), "#1f2937"),
                            ("TEXTCOLOR", (0, 0), (-1, 0), "#ffffff"),
                            ("GRID", (0, 0), (-1, -1), 0.5, "#cccccc"),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ]
                    )
                )
                story.append(table)
            else:
                story.append(Paragraph(str(content), styles["Normal"]))
            story.append(Spacer(1, 16))

        doc.build(story)
        return buffer.getvalue()

    async def finalize_report(self, report: Report, sections: Dict[str, Any]) -> Report:
        """Renders the PDF, uploads to Supabase Storage, marks report READY."""
        try:
            pdf_bytes = self.render_pdf(report.title, sections)
            storage_path = f"reports/{report.id}.pdf"
            file_url = upload_file_to_storage(storage_path, pdf_bytes, "application/pdf")
            return await self.report_repo.update(
                report, status=ReportStatus.READY, file_url=file_url
            )
        except Exception as exc:  # noqa: BLE001
            app_logger.error(f"Report generation failed for {report.id}: {exc}")
            return await self.report_repo.update(
                report, status=ReportStatus.FAILED, error_message=str(exc)
            )
