"""DOCX okuma motoru: başlığa göre bölümler, tablolar ve kaynak konumu."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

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

logger = get_logger("parsers.docx")

_DEFAULT_SECTION = "Giriş"


def _is_heading(paragraph: Paragraph) -> bool:
    style = paragraph.style
    name = (style.name or "") if style is not None else ""
    return name == "Title" or name.startswith("Heading")


def _row_values(row) -> list[str]:
    """Birleştirilmiş hücrenin metnini bir kez yazar, sütun sayısını korur."""
    values: list[str] = []
    previous = None
    for cell in row.cells:
        values.append("" if cell._tc is previous else cell.text.strip())
        previous = cell._tc
    return values


class DocxParser(BaseDocumentParser):
    """Word belgelerini okur.

    DOCX'te sabit sayfa numarası olmadığı için her başlık bölümü bir
    DocumentPage olarak döner. Üst/alt bilgi ve metin kutuları okunmaz.
    """

    supported_formats = (FileFormat.DOCX,)

    def parse(self, file_path: Path, record: DocumentRecord) -> ParsedDocument:
        path = Path(file_path)
        if not path.is_file():
            raise DocumentParseError("DOCX dosyası bulunamadı.", details={"path": str(path)})

        try:
            # Bellekten açılır: Windows'ta bozuk/okunan dosya kilitli kalmasın.
            document = Document(BytesIO(path.read_bytes()))
            result = ParsedDocument(record=record)
            self._read_body(document, result)
        except Exception as exc:
            logger.exception("DOCX okunamadı: %s", record.safe_filename)
            raise DocumentParseError("DOCX okunamadı; dosya bozuk olabilir.") from exc

        if not result.pages:
            result.warnings.append("Belgede okunabilir metin veya tablo bulunamadı.")

        title = document.core_properties.title
        if title:
            result.metadata["title"] = title
        return result

    def _read_body(self, document, result: ParsedDocument) -> None:
        section = _DEFAULT_SECTION
        lines: list[str] = []
        tables: list[TableData] = []

        def flush() -> None:
            if not lines and not tables:
                return
            result.pages.append(
                DocumentPage(
                    index=len(result.pages),
                    text="\n".join(lines),
                    page_label=section,
                    tables=list(tables),
                    metadata={"section": section},
                )
            )
            lines.clear()
            tables.clear()

        for block in document.iter_inner_content():
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                if _is_heading(block):
                    flush()
                    section = text
                lines.append(text)
            elif isinstance(block, Table):
                table = self._read_table(block, section, result)
                if table is not None:
                    tables.append(table)
                    result.tables.append(table)
        flush()

    def _read_table(
        self, block: Table, section: str, result: ParsedDocument
    ) -> TableData | None:
        rows = [_row_values(row) for row in block.rows]
        rows = [row for row in rows if any(row)]
        if not rows:
            return None
        title = f"Tablo {len(result.tables) + 1}"
        source = SourceRef(
            document_id=result.record.id,
            document_name=result.record.original_filename,
            section=f"{section} / {title}",
        )
        return TableData(headers=rows[0], rows=rows[1:], source=source, title=title)
