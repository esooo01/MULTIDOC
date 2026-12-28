"""Belge, sayfa, tablo, sürüm ve kaynak referansı domain modelleri."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.models.enums import DocumentStatus, DocumentType, FileFormat


def utc_now_iso() -> str:
    """UTC zaman damgasını ISO-8601 formatında döndürür."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class SourceRef:
    """Herhangi bir çıkarım veya bulgunun kesin kaynak konumu (provenance)."""

    document_id: str
    document_name: str
    page_number: int | None = None
    sheet_name: str | None = None
    cell_range: str | None = None
    section: str | None = None
    excerpt: str = ""

    def format_location(self) -> str:
        """İnsan tarafından okunabilir kaynak konumu metni üretir."""
        parts: list[str] = [self.document_name]
        if self.sheet_name:
            parts.append(f"Sayfa '{self.sheet_name}'")
        if self.cell_range:
            parts.append(f"Hücre {self.cell_range}")
        if self.page_number is not None:
            parts.append(f"s.{self.page_number}")
        if self.section:
            parts.append(self.section)
        return " | ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "document_name": self.document_name,
            "page_number": self.page_number,
            "sheet_name": self.sheet_name,
            "cell_range": self.cell_range,
            "section": self.section,
            "excerpt": self.excerpt,
        }


@dataclass
class TableData:
    """Belgeden çıkarılan yapılandırılmış tablo verisi."""

    headers: list[str]
    rows: list[list[str]]
    source: SourceRef | None = None
    title: str = ""


@dataclass
class DocumentPage:
    """Tek bir PDF/DOCX sayfası veya Excel çalışma sayfasının okunmuş içeriği."""

    index: int
    text: str
    page_label: str = ""
    extraction_method: str = "native"  # native | ocr | hybrid
    tables: list[TableData] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DocumentRecord:
    """Veritabanında saklanan belge meta verisi."""

    original_filename: str
    safe_filename: str
    storage_path: str
    file_format: FileFormat
    size_bytes: int
    sha256: str
    doc_type: DocumentType = DocumentType.OTHER
    id: str = field(default_factory=lambda: uuid4().hex)
    version_group: str = ""
    version_number: int = 1
    page_count: int = 0
    status: DocumentStatus = DocumentStatus.UPLOADED
    notes: str = ""
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        if not self.version_group:
            self.version_group = self.id
        if self.size_bytes < 0:
            raise ValueError("size_bytes negatif olamaz.")
        if self.version_number < 1:
            raise ValueError("version_number en az 1 olmalıdır.")


@dataclass
class ParsedDocument:
    """Okuma motorundan çıkan tam belge temsili."""

    record: DocumentRecord
    pages: list[DocumentPage] = field(default_factory=list)
    tables: list[TableData] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        return "\n\n".join(page.text for page in self.pages if page.text)

    @property
    def page_count(self) -> int:
        return len(self.pages)
