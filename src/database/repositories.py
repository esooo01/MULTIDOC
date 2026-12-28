"""SQLite için temel repository (veri erişim) sınıfları."""

from __future__ import annotations

from src.core.text import search_key

import json
import sqlite3

from uuid import uuid4

from src.core.exceptions import EntityNotFoundError
from src.database.connection import DatabaseManager
from src.models.analysis import AnalysisRun, Finding, MissingItem, ReportRecord
from src.models.document import DocumentRecord, SourceRef, utc_now_iso
from src.models.enums import (
    AnalysisStatus,
    DocumentStatus,
    DocumentType,
    FileFormat,
    FindingType,
    RiskLevel,
)


class DocumentRepository:
    """`documents` tablosu üzerinde güvenli CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    @staticmethod
    def _row_to_model(row: sqlite3.Row) -> DocumentRecord:
        return DocumentRecord(
            id=str(row["id"]),
            original_filename=str(row["original_filename"]),
            safe_filename=str(row["safe_filename"]),
            storage_path=str(row["storage_path"]),
            file_format=FileFormat(str(row["file_format"])),
            size_bytes=int(row["size_bytes"]),
            sha256=str(row["sha256"]),
            doc_type=DocumentType(str(row["doc_type"])),
            version_group=str(row["version_group"]),
            version_number=int(row["version_number"]),
            page_count=int(row["page_count"]),
            status=DocumentStatus(str(row["status"])),
            notes=str(row["notes"]),
            created_at=str(row["created_at"]),
        )

    def add(self, record: DocumentRecord) -> DocumentRecord:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, original_filename, safe_filename, storage_path, file_format,
                    size_bytes, sha256, doc_type, version_group, version_number,
                    page_count, status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    record.id,
                    record.original_filename,
                    record.safe_filename,
                    record.storage_path,
                    record.file_format.value,
                    record.size_bytes,
                    record.sha256,
                    record.doc_type.value,
                    record.version_group,
                    record.version_number,
                    record.page_count,
                    record.status.value,
                    record.notes,
                    record.created_at,
                ),
            )
        return record

    def get_by_id(self, document_id: str) -> DocumentRecord | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?;", (document_id,)).fetchone()
            return self._row_to_model(row) if row else None

    def get_by_sha256(self, sha256: str) -> DocumentRecord | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE sha256 = ? ORDER BY created_at DESC LIMIT 1;",
                (sha256,),
            ).fetchone()
            return self._row_to_model(row) if row else None

    def list_all(self, *, limit: int = 200) -> list[DocumentRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY created_at DESC LIMIT ?;",
                (limit,),
            ).fetchall()
            return [self._row_to_model(row) for row in rows]

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM documents;").fetchone()
            return int(row["cnt"]) if row else 0

    def delete(self, document_id: str) -> bool:
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM documents WHERE id = ?;", (document_id,))
            return cursor.rowcount > 0

    def update_doc_type(self, document_id: str, doc_type: DocumentType) -> bool:
        with self._db.connection() as conn:
            cursor = conn.execute(
                "UPDATE documents SET doc_type = ? WHERE id = ?;",
                (doc_type.value, document_id),
            )
            return cursor.rowcount > 0


class AnalysisRunRepository:
    """`analysis_runs` ve `analysis_run_documents` tabloları için CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def add(self, run: AnalysisRun) -> AnalysisRun:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO analysis_runs (
                    id, title, status, ai_enabled, ai_provider,
                    summary_json, error_message, created_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run.id,
                    run.title,
                    run.status.value,
                    1 if run.ai_enabled else 0,
                    run.ai_provider,
                    json.dumps(run.summary, ensure_ascii=False),
                    run.error_message,
                    run.created_at,
                    run.completed_at,
                ),
            )
            for doc_id in run.document_ids:
                conn.execute(
                    "INSERT INTO analysis_run_documents (analysis_run_id, document_id) VALUES (?, ?);",
                    (run.id, doc_id),
                )
        return run

    def search(self, text: str = "", limit: int = 100) -> list[AnalysisRun]:
        """Başlık veya belge adına göre süzer; en yeni üstte."""
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT r.id, r.title, group_concat(d.original_filename, ' ') AS names "
                "FROM analysis_runs r "
                "LEFT JOIN analysis_run_documents a ON a.analysis_run_id = r.id "
                "LEFT JOIN documents d ON d.id = a.document_id "
                "GROUP BY r.id ORDER BY r.created_at DESC;"
            ).fetchall()
        wanted = search_key(text)
        ids = [r["id"] for r in rows if wanted in search_key(f"{r['title']} {r['names'] or ''}")]
        return [self.get_by_id(run_id) for run_id in ids[:limit]]

    def delete(self, run_id: str) -> list[str]:
        """Oturumu siler; silinmesi gereken rapor dosyalarının yollarını döndürür."""
        with self._db.connection() as conn:
            paths = [
                row["file_path"]
                for row in conn.execute("SELECT file_path FROM reports WHERE analysis_run_id = ?;", (run_id,))
            ]
            conn.execute("DELETE FROM analysis_runs WHERE id = ?;", (run_id,))
        return paths

    def get_by_id(self, run_id: str) -> AnalysisRun | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM analysis_runs WHERE id = ?;", (run_id,)).fetchone()
            if not row:
                return None
            doc_rows = conn.execute(
                "SELECT document_id FROM analysis_run_documents WHERE analysis_run_id = ?;",
                (run_id,),
            ).fetchall()
            return AnalysisRun(
                id=str(row["id"]),
                title=str(row["title"]),
                document_ids=[str(r["document_id"]) for r in doc_rows],
                status=AnalysisStatus(str(row["status"])),
                ai_enabled=bool(row["ai_enabled"]),
                ai_provider=str(row["ai_provider"]),
                summary=json.loads(str(row["summary_json"] or "{}")),
                error_message=str(row["error_message"]),
                created_at=str(row["created_at"]),
                completed_at=str(row["completed_at"]) if row["completed_at"] else None,
            )

    def update_status(
        self,
        run_id: str,
        status: AnalysisStatus,
        *,
        summary: dict | None = None,
        error_message: str = "",
        completed_at: str | None = None,
    ) -> None:
        with self._db.connection() as conn:
            existing = conn.execute("SELECT id FROM analysis_runs WHERE id = ?;", (run_id,)).fetchone()
            if not existing:
                raise EntityNotFoundError(f"Analiz oturumu bulunamadı: {run_id}")
            conn.execute(
                """
                UPDATE analysis_runs
                SET status = ?,
                    summary_json = COALESCE(?, summary_json),
                    error_message = ?,
                    completed_at = COALESCE(?, completed_at)
                WHERE id = ?;
                """,
                (
                    status.value,
                    json.dumps(summary, ensure_ascii=False) if summary is not None else None,
                    error_message,
                    completed_at,
                    run_id,
                ),
            )

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM analysis_runs;").fetchone()
            return int(row["cnt"]) if row else 0


class ReportRepository:
    """`reports` tablosu için temel CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def add(self, report: ReportRecord) -> ReportRecord:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO reports (
                    id, analysis_run_id, file_path, report_format, size_bytes, sha256, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    report.id,
                    report.analysis_run_id,
                    report.file_path,
                    report.report_format,
                    report.size_bytes,
                    report.sha256,
                    report.created_at,
                ),
            )
        return report

    def list_recent(self, limit: int = 20) -> list[ReportRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM reports ORDER BY created_at DESC LIMIT ?;", (limit,)
            ).fetchall()
            return [ReportRecord(**dict(row)) for row in rows]

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM reports;").fetchone()
            return int(row["cnt"]) if row else 0


class FindingRepository:
    """`findings` tablosu üzerinde güvenli CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def add_many(self, analysis_run_id: str, findings: list[Finding]) -> None:
        if not findings:
            return
        with self._db.connection() as conn:
            conn.executemany(
                """
                INSERT INTO findings (
                    id, analysis_run_id, finding_type, title, description,
                    risk_level, rationale, confidence, recommendation,
                    analysis_method, sources_json, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                [
                    (
                        f.id,
                        analysis_run_id,
                        f.finding_type.value,
                        f.title,
                        f.description,
                        f.risk_level.value,
                        f.rationale,
                        f.confidence,
                        f.recommendation,
                        f.analysis_method,
                        json.dumps([s.to_dict() for s in f.sources], ensure_ascii=False),
                        json.dumps(f.metadata, ensure_ascii=False),
                    )
                    for f in findings
                ],
            )

    def list_by_run(self, analysis_run_id: str) -> list[Finding]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM findings WHERE analysis_run_id = ? ORDER BY rowid;",
                (analysis_run_id,),
            ).fetchall()
        results: list[Finding] = []
        for row in rows:
            raw_sources = json.loads(str(row["sources_json"] or "[]"))
            sources = [SourceRef(**item) for item in raw_sources]
            results.append(
                Finding(
                    id=str(row["id"]),
                    finding_type=FindingType(str(row["finding_type"])),
                    title=str(row["title"]),
                    description=str(row["description"]),
                    risk_level=RiskLevel(str(row["risk_level"])),
                    rationale=str(row["rationale"]),
                    confidence=float(row["confidence"]),
                    recommendation=str(row["recommendation"]),
                    analysis_method=str(row["analysis_method"]),
                    sources=sources,
                    metadata=json.loads(str(row["metadata_json"] or "{}")),
                )
            )
        return results

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM findings;").fetchone()
            return int(row["cnt"]) if row else 0


class MissingItemRepository:
    """`missing_items` tablosu üzerinde güvenli CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def add_many(self, analysis_run_id: str, items: list[MissingItem]) -> None:
        if not items:
            return
        with self._db.connection() as conn:
            conn.executemany(
                """
                INSERT INTO missing_items (
                    id, analysis_run_id, item_kind, requirement_name, description,
                    risk_level, rationale, target_doc_type, source_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                [
                    (
                        item.id,
                        analysis_run_id,
                        item.item_kind,
                        item.requirement_name,
                        item.description,
                        item.risk_level.value,
                        item.rationale,
                        item.target_doc_type.value if item.target_doc_type else None,
                        json.dumps(item.source.to_dict(), ensure_ascii=False)
                        if item.source
                        else None,
                    )
                    for item in items
                ],
            )

    def list_by_run(self, analysis_run_id: str) -> list[MissingItem]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM missing_items WHERE analysis_run_id = ? ORDER BY rowid;",
                (analysis_run_id,),
            ).fetchall()
        results: list[MissingItem] = []
        for row in rows:
            raw_source = row["source_json"]
            source = SourceRef(**json.loads(str(raw_source))) if raw_source else None
            raw_doc_type = row["target_doc_type"]
            results.append(
                MissingItem(
                    id=str(row["id"]),
                    item_kind=str(row["item_kind"]),
                    requirement_name=str(row["requirement_name"]),
                    description=str(row["description"]),
                    risk_level=RiskLevel(str(row["risk_level"])),
                    rationale=str(row["rationale"]),
                    target_doc_type=DocumentType(str(raw_doc_type)) if raw_doc_type else None,
                    source=source,
                )
            )
        return results

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM missing_items;").fetchone()
            return int(row["cnt"]) if row else 0


class DocumentRequirementRepository:
    """`document_requirements` tablosu üzerinde zorunlu belge şablonu CRUD işlemleri."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def add(
        self,
        *,
        profile_name: str,
        doc_type: DocumentType,
        description: str = "",
        is_mandatory: bool = True,
    ) -> str:
        req_id = uuid4().hex
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO document_requirements (
                    id, profile_name, doc_type, description, is_mandatory, created_at
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    req_id,
                    profile_name.strip() or "Varsayılan",
                    doc_type.value,
                    description.strip(),
                    1 if is_mandatory else 0,
                    utc_now_iso(),
                ),
            )
        return req_id

    def list_all(self) -> list[dict]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM document_requirements ORDER BY profile_name, created_at;"
            ).fetchall()
        return [
            {
                "id": str(row["id"]),
                "profile_name": str(row["profile_name"]),
                "doc_type": DocumentType(str(row["doc_type"])),
                "description": str(row["description"]),
                "is_mandatory": bool(row["is_mandatory"]),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]

    def list_mandatory_map(self, *, profile_name: str | None = None) -> dict[DocumentType, str]:
        with self._db.connection() as conn:
            if profile_name:
                rows = conn.execute(
                    """
                    SELECT doc_type, description FROM document_requirements
                    WHERE is_mandatory = 1 AND profile_name = ?
                    ORDER BY created_at;
                    """,
                    (profile_name,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT doc_type, description FROM document_requirements
                    WHERE is_mandatory = 1
                    ORDER BY created_at;
                    """
                ).fetchall()
        result: dict[DocumentType, str] = {}
        for row in rows:
            doc_type = DocumentType(str(row["doc_type"]))
            result.setdefault(doc_type, str(row["description"]))
        return result

    def delete(self, requirement_id: str) -> bool:
        with self._db.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM document_requirements WHERE id = ?;", (requirement_id,)
            )
            return cursor.rowcount > 0
