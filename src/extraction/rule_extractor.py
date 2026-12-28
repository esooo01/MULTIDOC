"""Kural tabanlı (regex) bilgi çıkarıcı."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from src.interfaces.extractor import BaseEntityExtractor
from src.models.document import DocumentPage, ParsedDocument, SourceRef
from src.models.entity import ExtractedEntity
from src.models.enums import EntityType, FileFormat

_MONTHS = {
    name: number
    for number, name in enumerate(
        ("ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz",
         "ağustos", "eylül", "ekim", "kasım", "aralık"),
        start=1,
    )
}

_NUMERIC_DATE = re.compile(r"(?<![\d.,/])(\d{1,2})([./])(\d{1,2})\2(\d{4})(?![\d/])")
_ISO_DATE = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])")
_TEXT_DATE = re.compile(r"(?<!\d)(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{4})(?!\d)")

_NUMBER = r"\d+(?:[.,]\d+)*"
_CURRENCY = r"(?:TL\b|TRY\b|USD\b|EUR\b|₺|\$|€)"
_AMOUNT = re.compile(
    rf"(?<![\w.,])(?:({_NUMBER})\s?({_CURRENCY})|([₺$€])\s?({_NUMBER}))"
)
_CURRENCY_CODES = {"TL": "TRY", "TRY": "TRY", "₺": "TRY", "USD": "USD", "$": "USD",
                   "EUR": "EUR", "€": "EUR"}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IBAN = re.compile(r"\bTR\d{2}(?: ?\d{4}){5} ?\d{2}\b")
_DOC_NUMBER = re.compile(
    r"(?i:sözleşme|fatura|belge|sipariş|teklif|dosya)\s+(?i:no|numarası)\s*[:.]?\s*"
    r"(?=[A-Za-z0-9/_-]*\d)([A-Z0-9][A-Za-z0-9/_-]*)"
)
_TAX_ID = re.compile(
    r"(?i:vergi\s*(?:kimlik\s*)?(?:no|numarası)|vkn|tckn)\s*[:.]?\s*(\d{10,11})(?!\d)"
)
_ORGANIZATION = re.compile(
    r"((?:[A-ZÇĞİÖŞÜ][\wçğıöşü&-]*[ \t]+){1,6}"
    r"(?:(?i:a\.\s?ş\.)|(?i:ltd\.[ \t]?şti\.)"
    r"|(?:Anonim|ANONİM|Limited|LİMİTED)[ \t]+(?:Şirketi|ŞİRKETİ)))"
)


def _valid_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def normalize_amount(raw: str) -> str | None:
    """'99.000,50' ve '99,000.50' biçimlerini '99000.50' yapar."""
    value = raw.strip()
    if not re.fullmatch(_NUMBER, value):
        return None
    separators = re.findall(r"[.,]", value)
    if separators:
        last = separators[-1]
        head, tail = value.rsplit(last, 1)
        mixed = len(set(separators)) == 2
        is_decimal = mixed or (len(separators) == 1 and len(tail) != 3)
        if is_decimal:
            value = re.sub(r"[.,]", "", head) + "." + tail
        else:
            value = re.sub(r"[.,]", "", value)
    try:
        return f"{Decimal(value):.2f}"
    except InvalidOperation:
        return None


def _valid_iban(iban: str) -> bool:
    moved = iban[4:] + iban[:4]
    return int("".join(str(int(char, 36)) for char in moved)) % 97 == 1


def _find(line: str):
    """Bir satırdaki (tür, ham değer, normal değer, güven, ek bilgi) sonuçları."""
    for m in _NUMERIC_DATE.finditer(line):
        iso = _valid_date(int(m[4]), int(m[3]), int(m[1]))
        if iso:
            yield EntityType.DATE, m[0], iso, 0.95, {}
    for m in _ISO_DATE.finditer(line):
        iso = _valid_date(int(m[1]), int(m[2]), int(m[3]))
        if iso:
            yield EntityType.DATE, m[0], iso, 0.95, {}
    for m in _TEXT_DATE.finditer(line):
        month = _MONTHS.get(m[2].replace("I", "ı").replace("İ", "i").lower())
        iso = _valid_date(int(m[3]), month, int(m[1])) if month else None
        if iso:
            yield EntityType.DATE, m[0], iso, 0.95, {}
    for m in _AMOUNT.finditer(line):
        number = normalize_amount(m[1] or m[4])
        if number:
            code = _CURRENCY_CODES[m[2] or m[3]]
            yield EntityType.AMOUNT, m[0], f"{number} {code}", 0.9, {"currency": code}
    for m in _EMAIL.finditer(line):
        yield EntityType.OTHER, m[0], m[0].lower(), 0.95, {"kind": "email"}
    for m in _IBAN.finditer(line):
        compact = m[0].replace(" ", "")
        if _valid_iban(compact):
            yield EntityType.IBAN, m[0], compact, 1.0, {}
    for m in _DOC_NUMBER.finditer(line):
        yield EntityType.DOCUMENT_NUMBER, m[1], m[1].upper(), 0.9, {}
    for m in _TAX_ID.finditer(line):
        yield EntityType.TAX_ID, m[1], m[1], 0.85, {}
    for m in _ORGANIZATION.finditer(line):
        name = " ".join(m[1].split())
        yield EntityType.ORGANIZATION, name, name, 0.7, {}


def _table_amounts(headers: list[str], row: list[str]):
    """'Tutar (TL)' gibi başlığı olan sütunlardaki sayıları tutar sayar."""
    for header, cell in zip(headers, row):
        if not re.search(r"(?i)tutar|fiyat|ücret|bedel", header):
            continue
        number = normalize_amount(cell)
        if not number:
            continue
        found = re.search(_CURRENCY, header)
        code = _CURRENCY_CODES[found[0]] if found else ""
        normalized = f"{number} {code}".strip()
        yield EntityType.AMOUNT, cell, normalized, 0.8, {"currency": code, "column": header}


class RuleBasedExtractor(BaseEntityExtractor):
    """Tarih, tutar, belge numarası, e-posta, IBAN, vergi no ve şirket adı bulur.

    Aynı sayfada aynı değer yalnızca bir kez döner.
    """

    def extract(self, document: ParsedDocument) -> list[ExtractedEntity]:
        entities: list[ExtractedEntity] = []
        seen: set[tuple[int, EntityType, str]] = set()

        for page in document.pages:
            found: list[tuple] = []
            for line in page.text.splitlines():
                found.extend((*item, line) for item in _find(line))
            for table in page.tables:
                for row in [table.headers, *table.rows]:
                    line = " | ".join(row)
                    for cell in row:
                        found.extend((*item, line) for item in _find(cell))
                for row in table.rows:
                    line = " | ".join(row)
                    found.extend((*item, line) for item in _table_amounts(table.headers, row))

            for entity_type, raw, normalized, confidence, attributes, line in found:
                key = (page.index, entity_type, normalized)
                if key in seen:
                    continue
                seen.add(key)
                entities.append(
                    ExtractedEntity(
                        entity_type=entity_type,
                        raw_value=raw,
                        normalized_value=normalized,
                        source=self._source(document, page, line),
                        confidence=confidence,
                        attributes=attributes,
                    )
                )
        return entities

    @staticmethod
    def _source(document: ParsedDocument, page: DocumentPage, line: str) -> SourceRef:
        record = document.record
        file_format = record.file_format
        return SourceRef(
            document_id=record.id,
            document_name=record.original_filename,
            page_number=page.index + 1 if file_format == FileFormat.PDF else None,
            sheet_name=page.page_label if file_format == FileFormat.XLSX else None,
            section=page.page_label if file_format == FileFormat.DOCX else None,
            excerpt=" ".join(line.split())[:200],
        )
