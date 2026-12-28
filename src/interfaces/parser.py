"""Belge okuma motorları için soyut temel sınıf."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from src.models.document import DocumentRecord, ParsedDocument
from src.models.enums import FileFormat


class BaseDocumentParser(ABC):
    """PDF, DOCX ve XLSX okuyucularının uygulaması gereken ortak sözleşme."""

    supported_formats: tuple[FileFormat, ...] = ()

    def can_parse(self, file_format: FileFormat) -> bool:
        return file_format in self.supported_formats

    @abstractmethod
    def parse(self, file_path: Path, record: DocumentRecord) -> ParsedDocument:
        """Belgeyi okuyarak sayfa, tablo ve kaynak bilgilerini çıkarır."""
