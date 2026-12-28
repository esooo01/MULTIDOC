"""Sistem sağlığı, dizin, veritabanı, bağımlılık ve AI durumu kontrol servisi."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from typing import Any

from src.core.config import AppConfig
from src.database.connection import DatabaseManager
from src.database.repositories import AnalysisRunRepository, DocumentRepository, ReportRepository
from src.database.schema import list_tables

# Gerçek kontrol edilecek harici paketler: (import_adi, gorunen_ad, asama)
OPTIONAL_DEPENDENCIES: tuple[tuple[str, str, str], ...] = (
    ("streamlit", "Streamlit (Arayüz)", "Aşama 2"),
    ("plotly", "Plotly (Grafikler)", "Aşama 2"),
    ("pandas", "Pandas (Veri İşleme)", "Aşama 3–11"),
    ("fitz", "PyMuPDF (PDF Okuma)", "Aşama 3"),
    ("docx", "python-docx (DOCX Okuma)", "Aşama 3"),
    ("openpyxl", "openpyxl (XLSX Okuma)", "Aşama 3"),
    ("pytesseract", "pytesseract (Opsiyonel OCR)", "Aşama 3"),
    ("networkx", "NetworkX (Bilgi Ağı)", "Aşama 9"),
    ("matplotlib", "Matplotlib (Görselleştirme)", "Aşama 9"),
    ("reportlab", "ReportLab (PDF Rapor)", "Aşama 12"),
    ("pytest", "pytest (Test)", "Tüm Aşamalar"),
)


@dataclass(frozen=True)
class DependencyStatus:
    """Tekil Python paketinin kurulu olup olmadığını gösterir."""

    import_name: str
    display_name: str
    phase: str
    installed: bool


@dataclass
class SystemHealthReport:
    """Uygulama altyapısının gerçek zamanlı sağlık raporu."""

    app_name: str
    app_version: str
    environment: str
    database_ok: bool
    database_path: str
    tables: list[str]
    directories_ok: bool
    document_count: int
    analysis_count: int
    report_count: int
    ai_configured: bool
    ai_provider: str
    ocr_enabled: bool
    dependencies: list[DependencyStatus] = field(default_factory=list)

    @property
    def is_healthy(self) -> bool:
        return self.database_ok and self.directories_ok

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "environment": self.environment,
            "is_healthy": self.is_healthy,
            "database_ok": self.database_ok,
            "database_path": self.database_path,
            "tables": self.tables,
            "directories_ok": self.directories_ok,
            "counts": {
                "documents": self.document_count,
                "analysis_runs": self.analysis_count,
                "reports": self.report_count,
            },
            "ai_configured": self.ai_configured,
            "ai_provider": self.ai_provider,
            "ocr_enabled": self.ocr_enabled,
            "dependencies": [
                {
                    "import_name": d.import_name,
                    "display_name": d.display_name,
                    "phase": d.phase,
                    "installed": d.installed,
                }
                for d in self.dependencies
            ],
        }


class HealthService:
    """Çalışma zamanı altyapı kontrollerini gerçek sistem verileriyle yürütür."""

    def __init__(
        self,
        config: AppConfig,
        db_manager: DatabaseManager,
        document_repo: DocumentRepository,
        analysis_repo: AnalysisRunRepository,
        report_repo: ReportRepository,
    ) -> None:
        self._config = config
        self._db = db_manager
        self._document_repo = document_repo
        self._analysis_repo = analysis_repo
        self._report_repo = report_repo

    @staticmethod
    def _check_dependencies() -> list[DependencyStatus]:
        statuses: list[DependencyStatus] = []
        for import_name, display_name, phase in OPTIONAL_DEPENDENCIES:
            installed = importlib.util.find_spec(import_name) is not None
            statuses.append(
                DependencyStatus(
                    import_name=import_name,
                    display_name=display_name,
                    phase=phase,
                    installed=installed,
                )
            )
        return statuses

    def check(self) -> SystemHealthReport:
        dirs_ok = all(
            d.exists() and d.is_dir()
            for d in (
                self._config.data_dir,
                self._config.uploads_dir,
                self._config.reports_dir,
                self._config.logs_dir,
            )
        )
        db_ok = self._db.ping()
        tables = list_tables(self._db) if db_ok else []
        doc_count = self._document_repo.count() if db_ok else 0
        run_count = self._analysis_repo.count() if db_ok else 0
        rep_count = self._report_repo.count() if db_ok else 0

        return SystemHealthReport(
            app_name=self._config.app_name,
            app_version=self._config.app_version,
            environment=self._config.app_env,
            database_ok=db_ok,
            database_path=str(self._config.database_path),
            tables=tables,
            directories_ok=dirs_ok,
            document_count=doc_count,
            analysis_count=run_count,
            report_count=rep_count,
            ai_configured=self._config.is_ai_configured,
            ai_provider=self._config.llm_provider,
            ocr_enabled=self._config.ocr_enabled,
            dependencies=self._check_dependencies(),
        )
