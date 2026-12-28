"""PDF rapor üretimi, kaydı ve geçmişi."""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from pathlib import Path

from src.models.analysis import ReportRecord
from src.reporting.pdf_report import build_pdf


def create_report(container, document_ids: list[str], template: str | None = None) -> ReportRecord:
    """Riski hesaplar, PDF üretir ve SHA-256 özetiyle kaydeder."""
    assessment, rows = container.risk_service.analyze(document_ids, template)
    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    data = build_pdf([records[i] for i in document_ids], assessment, rows)
    report = ReportRecord(
        analysis_run_id=container.risk_service.last_run_id,
        file_path="",
        sha256=sha256(data).hexdigest(),
        size_bytes=len(data),
    )
    folder = Path(container.config.reports_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"rapor_{datetime.now():%Y%m%d_%H%M%S}_{report.id[:8]}.pdf"
    path.write_bytes(data)
    report.file_path = str(path)
    container.report_repo.add(report)
    return report
