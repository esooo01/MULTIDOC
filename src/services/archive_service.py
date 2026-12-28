"""Belgeyi doğrular, okur, diske kaydeder ve veritabanına arşivler."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from src.core.config import AppConfig
from src.core.exceptions import AppError, EntityNotFoundError
from src.core.logger import get_logger
from src.core.security import ensure_within_directory, validate_uploaded_file
from src.database.connection import DatabaseManager
from src.database.repositories import DocumentRepository
from src.extraction.rule_extractor import RuleBasedExtractor
from src.models.document import (
    DocumentPage,
    DocumentRecord,
    ParsedDocument,
    SourceRef,
    TableData,
)
from src.models.entity import ExtractedEntity
from src.models.enums import DocumentStatus, DocumentType, EntityType, FileFormat
from src.parsers.docx_parser import DocxParser
from src.parsers.pdf_parser import PdfParser
from src.parsers.xlsx_parser import XlsxParser

logger = get_logger("services.archive")


@dataclass
class ArchiveResult:
    """Tek bir dosyanın arşivleme sonucu."""

    record: DocumentRecord
    is_duplicate: bool = False
    warnings: list[str] = field(default_factory=list)


class ArchiveService:
    def __init__(
        self,
        *,
        config: AppConfig,
        db_manager: DatabaseManager,
        document_repo: DocumentRepository,
    ) -> None:
        self._config = config
        self._db = db_manager
        self._documents = document_repo
        self._extractor = RuleBasedExtractor()
        self._parsers = {
            FileFormat.PDF: PdfParser(),
            FileFormat.DOCX: DocxParser(),
            FileFormat.XLSX: XlsxParser(),
        }

    def archive(
        self, filename: str, content: bytes, *, doc_type: DocumentType = DocumentType.OTHER
    ) -> ArchiveResult:
        """Hata durumunda AppError yükseltir; yarım kayıt veya dosya bırakmaz."""
        info = validate_uploaded_file(
            filename,
            content,
            allowed_extensions=self._config.allowed_extensions,
            max_file_size_bytes=self._config.max_file_size_bytes,
            max_uncompressed_zip_bytes=self._config.max_uncompressed_zip_bytes,
        )

        existing = self._documents.get_by_sha256(info.sha256)
        if existing:
            return ArchiveResult(record=existing, is_duplicate=True)

        file_format = FileFormat(info.extension.lstrip("."))
        record = DocumentRecord(
            original_filename=info.original_filename,
            safe_filename=info.safe_filename,
            storage_path="",
            file_format=file_format,
            size_bytes=info.size_bytes,
            sha256=info.sha256,
            doc_type=doc_type,
        )
        path = ensure_within_directory(
            self._config.uploads_dir / f"{record.id}_{info.safe_filename}",
            self._config.uploads_dir,
        )
        record.storage_path = str(path)

        saved = False
        try:
            self._write_file(path, content)
            parsed = self._parsers[file_format].parse(path, record)
            record.page_count = parsed.page_count
            record.status = DocumentStatus.ARCHIVED
            record.notes = "\n".join(parsed.warnings)
            self._save(parsed)
            saved = True
        finally:
            if not saved:
                path.unlink(missing_ok=True)

        logger.info("Belge arşivlendi: %s", record.id)
        return ArchiveResult(record=record, warnings=parsed.warnings)

    def extract_entities(self, document_id: str) -> int:
        """Arşivdeki bir belgenin bilgilerini yeniden çıkarır; bulunan sayıyı döndürür."""
        record = self._documents.get_by_id(document_id)
        if record is None:
            raise EntityNotFoundError("Belge bulunamadı.")
        parsed = ParsedDocument(record=record, pages=self.get_content(document_id))
        entities = self._extractor.extract(parsed)
        with self._db.connection() as conn:
            conn.execute("DELETE FROM extracted_entities WHERE document_id = ?;", (document_id,))
            self._insert_entities(conn, entities)
        return len(entities)

    def get_entities(self, document_id: str) -> list[ExtractedEntity]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT e.*, d.original_filename FROM extracted_entities e "
                "JOIN documents d ON d.id = e.document_id "
                "WHERE e.document_id = ? ORDER BY e.rowid;",
                (document_id,),
            ).fetchall()
        return [
            ExtractedEntity(
                id=row["id"],
                entity_type=EntityType(row["entity_type"]),
                raw_value=row["raw_value"],
                normalized_value=row["normalized_value"],
                source=SourceRef(
                    document_id=document_id,
                    document_name=row["original_filename"],
                    page_number=row["page_number"],
                    sheet_name=row["sheet_name"],
                    cell_range=row["cell_range"],
                    section=row["section"],
                    excerpt=row["excerpt"],
                ),
                confidence=row["confidence"],
                extraction_method=row["extraction_method"],
                attributes=json.loads(row["attributes_json"]),
            )
            for row in rows
        ]

    @staticmethod
    def _insert_entities(conn, entities: list[ExtractedEntity]) -> None:
        conn.executemany(
            """
            INSERT INTO extracted_entities (
                id, document_id, entity_type, raw_value, normalized_value,
                page_number, sheet_name, cell_range, section, excerpt,
                confidence, extraction_method, attributes_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            [
                (
                    e.id, e.source.document_id, e.entity_type.value, e.raw_value,
                    e.normalized_value, e.source.page_number, e.source.sheet_name,
                    e.source.cell_range, e.source.section, e.source.excerpt,
                    e.confidence, e.extraction_method,
                    json.dumps(e.attributes, ensure_ascii=False),
                )
                for e in entities
            ],
        )

    def delete_document(self, document_id: str) -> None:
        """Belgeyi, dosyasını ve bu belgeyi içeren analizlerle raporlarını siler."""
        record = self.get_record(document_id)
        with self._db.connection() as conn:
            run_ids = "SELECT analysis_run_id FROM analysis_run_documents WHERE document_id = ?"
            files = [
                row["file_path"]
                for row in conn.execute(
                    f"SELECT file_path FROM reports WHERE analysis_run_id IN ({run_ids});", (document_id,)
                )
            ]
            conn.execute(f"DELETE FROM analysis_runs WHERE id IN ({run_ids});", (document_id,))
            conn.execute("DELETE FROM documents WHERE id = ?;", (document_id,))
        for path in [*files, record.storage_path]:
            Path(path).unlink(missing_ok=True)

    def get_record(self, document_id: str) -> DocumentRecord:
        record = self._documents.get_by_id(document_id)
        if record is None:
            raise EntityNotFoundError("Belge bulunamadı.")
        return record

    def get_content(self, document_id: str) -> list[DocumentPage]:
        """Arşivlenmiş belgenin sayfalarını tablolarıyla birlikte döndürür."""
        with self._db.connection() as conn:
            page_rows = conn.execute(
                "SELECT * FROM document_pages WHERE document_id = ? ORDER BY page_index;",
                (document_id,),
            ).fetchall()
            table_rows = conn.execute(
                "SELECT * FROM document_tables WHERE document_id = ? "
                "ORDER BY page_index, table_index;",
                (document_id,),
            ).fetchall()

        pages = [
            DocumentPage(
                index=row["page_index"],
                text=row["content_text"],
                page_label=row["page_label"],
                extraction_method=row["extraction_method"],
                metadata=json.loads(row["metadata_json"]),
            )
            for row in page_rows
        ]
        by_index = {page.index: page for page in pages}
        for row in table_rows:
            by_index[row["page_index"]].tables.append(
                TableData(
                    headers=json.loads(row["headers_json"]),
                    rows=json.loads(row["rows_json"]),
                    title=row["title"],
                )
            )
        return pages

    @staticmethod
    def _write_file(path: Path, content: bytes) -> None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        except OSError as exc:
            raise AppError("Dosya diske kaydedilemedi.") from exc

    def _save(self, parsed: ParsedDocument) -> None:
        """Belge, sayfalar ve tablolar tek işlemde yazılır."""
        record = parsed.record
        entities = self._extractor.extract(parsed)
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
                    record.id, record.original_filename, record.safe_filename,
                    record.storage_path, record.file_format.value, record.size_bytes,
                    record.sha256, record.doc_type.value, record.version_group,
                    record.version_number, record.page_count, record.status.value,
                    record.notes, record.created_at,
                ),
            )
            for page in parsed.pages:
                conn.execute(
                    """
                    INSERT INTO document_pages (
                        document_id, page_index, page_label,
                        extraction_method, content_text, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        record.id, page.index, page.page_label, page.extraction_method,
                        page.text, json.dumps(page.metadata, ensure_ascii=False),
                    ),
                )
                for table_index, table in enumerate(page.tables):
                    conn.execute(
                        """
                        INSERT INTO document_tables (
                            document_id, page_index, table_index, title,
                            headers_json, rows_json, source_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            record.id, page.index, table_index, table.title,
                            json.dumps(table.headers, ensure_ascii=False),
                            json.dumps(table.rows, ensure_ascii=False),
                            json.dumps(
                                table.source.to_dict() if table.source else {},
                                ensure_ascii=False,
                            ),
                        ),
                    )
            self._insert_entities(conn, entities)
