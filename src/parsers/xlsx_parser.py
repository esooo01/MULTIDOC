"""XLSX okuma motoru (openpyxl): her çalışma sayfası bir sayfa ve bir tablo olur."""

from __future__ import annotations

import re

from datetime import date, datetime
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from src.core.exceptions import DocumentParseError
from src.core.logger import get_logger
from src.interfaces.parser import BaseDocumentParser
from src.models.document import (
    DocumentPage,
    DocumentRecord,
    ParsedDocument,
    SourceRef,
    TableData,
)
from src.models.enums import FileFormat

logger = get_logger("parsers.xlsx")


def _to_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime) and value.time() == datetime.min.time():
        return value.date().isoformat()
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


_HEADER_WORDS = re.compile(r"(?i)tutar|fiyat|ücret|bedel|miktar|adet|kalem")


def _header_row(rows: list[list[str]]) -> int:
    """Tablo başlığını bulur; üstteki açıklama satırları başlık sayılmaz."""
    for index, row in enumerate(rows):
        cells = [cell for cell in row if cell]
        if len(cells) >= 2 and sum(bool(_HEADER_WORDS.search(cell)) for cell in cells) >= 2:
            return index
    return 0


def _trim(rows: list[list[str]]) -> list[list[str]]:
    """Boş satırları ve tamamen boş sütunları atar."""
    rows = [row for row in rows if any(row)]
    if not rows:
        return []
    used = [i for i in range(max(map(len, rows))) if any(i < len(r) and r[i] for r in rows)]
    return [[row[i] if i < len(row) else "" for i in used] for row in rows]


class XlsxParser(BaseDocumentParser):
    """Excel belgelerini okur.

    Formüllerin kendisi değil, Excel'in en son kaydettiği sonuçları okunur.
    Grafikler ve görseller okunmaz.
    """

    supported_formats = (FileFormat.XLSX,)

    def parse(self, file_path: Path, record: DocumentRecord) -> ParsedDocument:
        path = Path(file_path)
        if not path.is_file():
            raise DocumentParseError("XLSX dosyası bulunamadı.", details={"path": str(path)})

        workbook = None
        try:
            workbook = load_workbook(BytesIO(path.read_bytes()), read_only=True, data_only=True)
            result = ParsedDocument(record=record)
            for sheet in workbook.worksheets:
                self._read_sheet(sheet, result)
        except Exception as exc:
            logger.exception("XLSX okunamadı: %s", record.safe_filename)
            raise DocumentParseError("XLSX okunamadı; dosya bozuk olabilir.") from exc
        finally:
            if workbook is not None:
                workbook.close()

        return result

    def _read_sheet(self, sheet, result: ParsedDocument) -> None:
        name = sheet.title
        rows = _trim([[_to_text(v) for v in row] for row in sheet.iter_rows(values_only=True)])
        tables: list[TableData] = []

        if not rows:
            result.warnings.append(f"'{name}' sayfası boş.")
        else:
            source = SourceRef(
                document_id=result.record.id,
                document_name=result.record.original_filename,
                section=name,
            )
            start = _header_row(rows)
            tables.append(
                TableData(headers=rows[start], rows=rows[start + 1 :], source=source, title=name)
            )

        result.pages.append(
            DocumentPage(
                index=len(result.pages),
                text="\n".join(" | ".join(row) for row in rows),
                page_label=name,
                tables=tables,
                metadata={"section": name},
            )
        )
        result.tables.extend(tables)
