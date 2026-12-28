"""Dashboard ve arşiv ekranları için salt-okunur, gerçek SQLite istatistik servisi."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.database.connection import DatabaseManager
from src.models.enums import DocumentType, RiskLevel


@dataclass(frozen=True)
class RecentAnalysisItem:
    """Dashboard 'Son Analizler' listesi için özet kayıt."""

    id: str
    title: str
    status: str
    document_count: int
    finding_count: int
    ai_enabled: bool
    created_at: str
    completed_at: str | None


@dataclass(frozen=True)
class RecentDocumentItem:
    """Dashboard 'Son Yüklenen Belgeler' ve özet görünümler için kayıt."""

    id: str
    original_filename: str
    file_format: str
    doc_type: str
    doc_type_label: str
    size_bytes: int
    status: str
    page_count: int
    version_number: int
    created_at: str


@dataclass
class DashboardSnapshot:
    """Ana dashboard'daki tüm KPI kartları, grafikler ve listeler için gerçek veri özeti."""

    total_documents: int = 0
    analyzed_documents: int = 0
    total_inconsistencies: int = 0
    critical_risks: int = 0
    total_reports: int = 0
    total_analyses: int = 0
    total_missing_items: int = 0
    risk_distribution: dict[str, int] = field(
        default_factory=lambda: {level.value: 0 for level in RiskLevel}
    )
    doc_type_distribution: dict[str, int] = field(default_factory=dict)
    format_distribution: dict[str, int] = field(default_factory=dict)
    recent_analyses: list[RecentAnalysisItem] = field(default_factory=list)
    recent_documents: list[RecentDocumentItem] = field(default_factory=list)

    @property
    def has_risk_data(self) -> bool:
        return sum(self.risk_distribution.values()) > 0

    @property
    def has_doc_type_data(self) -> bool:
        return sum(self.doc_type_distribution.values()) > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_documents": self.total_documents,
            "analyzed_documents": self.analyzed_documents,
            "total_inconsistencies": self.total_inconsistencies,
            "critical_risks": self.critical_risks,
            "total_reports": self.total_reports,
            "total_analyses": self.total_analyses,
            "total_missing_items": self.total_missing_items,
            "risk_distribution": dict(self.risk_distribution),
            "doc_type_distribution": dict(self.doc_type_distribution),
            "format_distribution": dict(self.format_distribution),
        }


def _doc_type_label(raw_value: str) -> str:
    try:
        return DocumentType(raw_value).label_tr
    except ValueError:
        return raw_value


class DashboardService:
    """Tüm metrikleri doğrudan SQLite tablolarından hesaplar; sahte veri üretmez."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def get_snapshot(self, *, recent_limit: int = 6) -> DashboardSnapshot:
        """Güncel veritabanı durumuna göre dashboard anlık görüntüsünü döndürür."""
        with self._db.connection() as conn:
            total_documents = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM documents;").fetchone()["cnt"]
            )
            analyzed_documents = int(
                conn.execute(
                    "SELECT COUNT(DISTINCT document_id) AS cnt FROM analysis_run_documents;"
                ).fetchone()["cnt"]
            )
            # Aynı türde ve aynı belgelerle yinelenen analizlerde yalnızca en yenisi sayılır.
            newest: dict[tuple, str] = {}
            for run in conn.execute(
                "SELECT id, title FROM analysis_runs ORDER BY created_at, rowid;"
            ).fetchall():
                docs = conn.execute(
                    "SELECT document_id FROM analysis_run_documents WHERE analysis_run_id = ? "
                    "ORDER BY document_id;",
                    (run["id"],),
                ).fetchall()
                newest[(run["title"], *[d["document_id"] for d in docs])] = run["id"]
            current = ",".join(f"'{run_id}'" for run_id in newest.values() if run_id.isalnum()) or "''"
            total_inconsistencies = int(
                conn.execute(
                    f"""
                    SELECT COUNT(*) AS cnt
                    FROM findings
                    WHERE finding_type IN ('tutarsizlik', 'anlamsal_celiski')
                      AND analysis_run_id IN ({current});
                    """
                ).fetchone()["cnt"]
            )
            critical_findings = int(
                conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM findings WHERE risk_level = 'critical' AND analysis_run_id IN ({current});"
                ).fetchone()["cnt"]
            )
            critical_missing = int(
                conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM missing_items WHERE risk_level = 'critical' AND analysis_run_id IN ({current});"
                ).fetchone()["cnt"]
            )
            total_reports = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM reports;").fetchone()["cnt"]
            )
            total_analyses = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM analysis_runs;").fetchone()["cnt"]
            )
            total_missing_items = int(
                conn.execute(f"SELECT COUNT(*) AS cnt FROM missing_items WHERE analysis_run_id IN ({current});").fetchone()["cnt"]
            )

            # Risk dağılımı (bulgular + eksik öğeler)
            risk_distribution = {level.value: 0 for level in RiskLevel}
            for table in ("findings", "missing_items"):
                rows = conn.execute(
                    f"SELECT risk_level, COUNT(*) AS cnt FROM {table} WHERE analysis_run_id IN ({current}) GROUP BY risk_level;"
                ).fetchall()
                for row in rows:
                    key = str(row["risk_level"])
                    if key in risk_distribution:
                        risk_distribution[key] += int(row["cnt"])

            # Belge türü dağılımı
            doc_type_distribution: dict[str, int] = {}
            doc_type_rows = conn.execute(
                "SELECT doc_type, COUNT(*) AS cnt FROM documents GROUP BY doc_type ORDER BY cnt DESC;"
            ).fetchall()
            for row in doc_type_rows:
                doc_type_distribution[_doc_type_label(str(row["doc_type"]))] = int(row["cnt"])

            # Dosya formatı dağılımı
            format_distribution: dict[str, int] = {}
            fmt_rows = conn.execute(
                "SELECT file_format, COUNT(*) AS cnt FROM documents GROUP BY file_format ORDER BY cnt DESC;"
            ).fetchall()
            for row in fmt_rows:
                format_distribution[str(row["file_format"]).upper()] = int(row["cnt"])

            # Son analiz oturumları
            run_rows = conn.execute(
                """
                SELECT
                    r.id,
                    r.title,
                    r.status,
                    r.ai_enabled,
                    r.created_at,
                    r.completed_at,
                    (SELECT COUNT(*) FROM analysis_run_documents ard WHERE ard.analysis_run_id = r.id) AS doc_cnt,
                    (SELECT COUNT(*) FROM findings f WHERE f.analysis_run_id = r.id) AS finding_cnt
                FROM analysis_runs r
                ORDER BY r.created_at DESC
                LIMIT ?;
                """,
                (recent_limit,),
            ).fetchall()
            recent_analyses = [
                RecentAnalysisItem(
                    id=str(row["id"]),
                    title=str(row["title"]),
                    status=str(row["status"]),
                    document_count=int(row["doc_cnt"]),
                    finding_count=int(row["finding_cnt"]),
                    ai_enabled=bool(row["ai_enabled"]),
                    created_at=str(row["created_at"]),
                    completed_at=str(row["completed_at"]) if row["completed_at"] else None,
                )
                for row in run_rows
            ]

            # Son yüklenen belgeler
            doc_rows = conn.execute(
                """
                SELECT id, original_filename, file_format, doc_type, size_bytes,
                       status, page_count, version_number, created_at
                FROM documents
                ORDER BY created_at DESC
                LIMIT ?;
                """,
                (recent_limit,),
            ).fetchall()
            recent_documents = [
                RecentDocumentItem(
                    id=str(row["id"]),
                    original_filename=str(row["original_filename"]),
                    file_format=str(row["file_format"]).upper(),
                    doc_type=str(row["doc_type"]),
                    doc_type_label=_doc_type_label(str(row["doc_type"])),
                    size_bytes=int(row["size_bytes"]),
                    status=str(row["status"]),
                    page_count=int(row["page_count"]),
                    version_number=int(row["version_number"]),
                    created_at=str(row["created_at"]),
                )
                for row in doc_rows
            ]

        return DashboardSnapshot(
            total_documents=total_documents,
            analyzed_documents=analyzed_documents,
            total_inconsistencies=total_inconsistencies,
            critical_risks=critical_findings + critical_missing,
            total_reports=total_reports,
            total_analyses=total_analyses,
            total_missing_items=total_missing_items,
            risk_distribution=risk_distribution,
            doc_type_distribution=doc_type_distribution,
            format_distribution=format_distribution,
            recent_analyses=recent_analyses,
            recent_documents=recent_documents,
        )
