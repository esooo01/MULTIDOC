"""PDF okuma motoru (PyMuPDF): sayfa metni, tablolar ve kaynak konumu."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pymupdf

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

logger = get_logger("parsers.pdf")

_OCR_LANGUAGES = "tur+eng"
_MIN_TEXT = 20  # bundan az metni olan resimli sayfa taranmış sayılır


def find_tessdata() -> str | None:
    """tur ve eng dil dosyalarının bulunduğu klasörü arar."""
    candidates = [
        os.environ.get("TESSDATA_PREFIX", ""),
        str(Path(__file__).resolve().parents[2] / "tessdata"),
        r"C:\Program Files\Tesseract-OCR\tessdata",
    ]
    for folder in candidates:
        if folder and all(
            (Path(folder) / f"{lang}.traineddata").is_file()
            for lang in _OCR_LANGUAGES.split("+")
        ):
            return _ascii_folder(Path(folder))
    return None


def _ascii_folder(folder: Path) -> str:
    """Tesseract Windows'ta 'ü' gibi harfli yolları açamayabilir; dosyalar kopyalanır."""
    if str(folder).isascii():
        return str(folder)
    target = Path(tempfile.gettempdir()) / "multidoc_tessdata"
    try:
        target.mkdir(parents=True, exist_ok=True)
        for lang in _OCR_LANGUAGES.split("+"):
            source = folder / f"{lang}.traineddata"
            copy = target / source.name
            if not copy.is_file() or copy.stat().st_size != source.stat().st_size:
                shutil.copyfile(source, copy)
    except OSError:
        logger.exception("OCR dil dosyaları kopyalanamadı")
        return str(folder)
    return str(target)


class PdfParser(BaseDocumentParser):
    """Metin katmanı olan PDF belgelerini okur. OCR bu aşamada yoktur."""

    supported_formats = (FileFormat.PDF,)

    def parse(self, file_path: Path, record: DocumentRecord) -> ParsedDocument:
        path = Path(file_path)
        if not path.is_file():
            raise DocumentParseError("PDF dosyası bulunamadı.", details={"path": str(path)})

        try:
            # Bellekten açılır: Windows'ta bozuk dosya kilitli kalmasın.
            pdf = pymupdf.open(stream=path.read_bytes(), filetype="pdf")
        except Exception as exc:
            raise DocumentParseError("PDF açılamadı; dosya bozuk olabilir.") from exc

        with pdf:
            if pdf.needs_pass:
                raise DocumentParseError("PDF parola korumalı olduğu için okunamadı.")
            if pdf.page_count == 0:
                raise DocumentParseError("PDF içinde okunabilir sayfa yok.")

            result = ParsedDocument(record=record)
            for index in range(pdf.page_count):
                self._read_page(pdf, index, result)

            result.metadata = {key: value for key, value in (pdf.metadata or {}).items() if value}

        return result

    def _read_page(self, pdf: pymupdf.Document, index: int, result: ParsedDocument) -> None:
        number = index + 1
        try:
            page = pdf.load_page(index)
            text = page.get_text("text", sort=True).strip()
        except Exception:
            logger.exception("PDF sayfası okunamadı: %s", number)
            result.warnings.append(f"Sayfa {number} okunamadı.")
            # Sayfa numaraları kaymasın diye boş kayıt eklenir.
            result.pages.append(DocumentPage(index=index, text="", page_label=str(number)))
            return

        method = "native"
        if len(text) < _MIN_TEXT and page.get_images():
            recognized = self._ocr(page, number, result)
            if len(recognized) > len(text):
                text, method = recognized, "ocr"
        elif not text:
            result.warnings.append(f"Sayfa {number}: metin bulunamadı.")

        tables = self._read_tables(page, number, result)
        result.pages.append(
            DocumentPage(
                index=index,
                text=text,
                page_label=str(number),
                tables=tables,
                extraction_method=method,
            )
        )
        result.tables.extend(tables)

    def _ocr(self, page: pymupdf.Page, number: int, result: ParsedDocument) -> str:
        tessdata = find_tessdata()
        if tessdata is None:
            result.warnings.append(
                f"Sayfa {number}: taranmış görüntü; OCR dil dosyaları (tessdata) bulunamadı."
            )
            return ""
        try:
            textpage = page.get_textpage_ocr(
                language=_OCR_LANGUAGES, dpi=300, full=True, tessdata=tessdata
            )
            text = page.get_text("text", textpage=textpage).strip()
        except Exception:
            logger.exception("OCR başarısız, sayfa: %s", number)
            result.warnings.append(f"Sayfa {number}: OCR başarısız oldu.")
            return ""
        note = "OCR ile okundu, değerleri kontrol edin." if text else "OCR metin bulamadı."
        result.warnings.append(f"Sayfa {number}: {note}")
        return text

    def _read_tables(
        self, page: pymupdf.Page, number: int, result: ParsedDocument
    ) -> list[TableData]:
        try:
            try:
                # Hücre sınırları çizgilerden okunur; düzen analizi boş sütun üretebiliyor.
                found = page.find_tables(use_layout=False).tables
            except TypeError:  # use_layout parametresi olmayan eski PyMuPDF
                found = page.find_tables().tables
            raw_tables = [table.extract() for table in found]
        except Exception:
            logger.exception("Tablo okunamadı, sayfa: %s", number)
            result.warnings.append(f"Sayfa {number}: tablolar okunamadı.")
            return []

        tables: list[TableData] = []
        for raw in raw_tables:
            rows = [[(cell or "").strip() for cell in row] for row in raw]
            rows = [row for row in rows if any(row)]
            if not rows:
                continue
            title = f"Tablo {len(tables) + 1}"
            source = SourceRef(
                document_id=result.record.id,
                document_name=result.record.original_filename,
                page_number=number,
                section=title,
            )
            tables.append(
                TableData(headers=rows[0], rows=rows[1:], source=source, title=title)
            )
        return tables
