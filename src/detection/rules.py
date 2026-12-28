"""Kural tabanlı tutarsızlık ve eksik bilgi tespiti."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from src.extraction.rule_extractor import normalize_amount
from src.models.document import DocumentPage, TableData
from src.models.entity import ExtractedEntity
from src.models.enums import EntityType

_VALUE_COLUMNS = re.compile(r"(?i)tutar|fiyat|ücret|bedel|miktar|adet")
_MONEY_COLUMNS = re.compile(r"(?i)tutar|bedel")
_TOTAL_LABELS = ("toplam", "genel toplam")
_LABEL_COLUMNS = re.compile(r"(?i)kalem|ürün|hizmet|açıklama|malzeme")
_SUMMARY_ROW = re.compile(r"^(ara toplam|genel toplam|toplam|kdv|iskonto|indirim)\b")

INCONSISTENCY = "Tutarsızlık"
CALCULATION = "Hesap Hatası"
MISSING = "Eksik Bilgi"


@dataclass
class DocumentContent:
    """Tek bir belgenin karşılaştırmada kullanılan içeriği."""

    name: str
    pages: list[DocumentPage]
    entities: list[ExtractedEntity]
    document_id: str = ""


@dataclass
class Issue:
    category: str
    title: str
    details: str


def _fold(text: str) -> str:
    return " ".join(text.replace("İ", "i").replace("I", "ı").lower().split())


def _number(cell: str) -> Decimal | None:
    value = normalize_amount(re.sub(r"(?i)\s*(tl|try|₺|usd|eur|\$|€)\s*", "", cell))
    return Decimal(value) if value else None


def _currency(text: str) -> str:
    """Hücre veya sütun başlığındaki para birimi; belirtilmemişse boş."""
    folded = _fold(text)
    for code, pattern in (("TL", r"₺|\btl\b|\btry\b"), ("USD", r"\$|\busd\b"), ("EUR", r"€|\beur\b")):
        if re.search(pattern, folded):
            return code
    return ""


def _tables(document: DocumentContent) -> list[tuple[str, TableData]]:
    return [
        (page.page_label or str(page.index + 1), table)
        for page in document.pages
        for table in page.tables
    ]


def _label_column(table: TableData) -> int:
    """Kalem adının bulunduğu sütun ('Sıra No' gibi sütunlar atlanır)."""
    for index, header in enumerate(table.headers):
        if _LABEL_COLUMNS.search(header):
            return index
    return 0


def _item_key(label: str) -> str:
    """'Bakım', 'Bakım hizmeti' ve 'Bakım bedeli' aynı kalem sayılır."""
    words = _fold(label).split()
    while len(words) > 1 and words[-1] in ("hizmeti", "hizmet", "bedeli", "ücreti"):
        words.pop()
    return " ".join(words)


_TEXT_VALUE = re.compile(
    r"(?<![\w])((?:sözleşme|toplam|hizmet|bakım|kira|teslim|teslimat|garanti|ödeme)\s+"
    r"(?:bedeli|tutarı|ücreti|süresi|vadesi))\s*[:=]?\s*"
    r"(\d+(?:[.,]\d+)*)\s*(tl\b|try\b|₺|usd\b|eur\b|\$|€|gün|hafta|ay\b|yıl)"
)


def _check_text_values(documents: list[DocumentContent]) -> list[Issue]:
    """Düz cümlelerdeki aynı adlı tutar ve süreleri karşılaştırır."""
    found: dict[str, dict[int, set[tuple[Decimal, str]]]] = {}
    shown: dict[tuple[str, int], list[str]] = {}
    for position, document in enumerate(documents):
        for page in document.pages:
            for line in page.text.splitlines():
                if sum(bool(c.strip()) for c in line.split("|")) > 1:
                    continue
                for match in _TEXT_VALUE.finditer(_fold(line)):
                    label, number, unit = match.groups()
                    value = normalize_amount(number)
                    if value is None:
                        continue
                    unit = _currency(unit) or unit
                    found.setdefault(label, {}).setdefault(position, set()).add((Decimal(value), unit))
                    shown.setdefault((label, position), []).append(f"{number} {unit.upper() if unit in ('TL', 'USD', 'EUR') else unit}")
    issues = []
    for label, by_document in found.items():
        if len(by_document) < 2 or set.intersection(*by_document.values()):
            continue
        details = "; ".join(
            f"{documents[i].name}: {', '.join(dict.fromkeys(shown[(label, i)]))}" for i in by_document
        )
        issues.append(Issue(INCONSISTENCY, f"Metinde {label} uyuşmuyor", details))
    return issues


def _row_label(row: list[str], column: int) -> str:
    return row[column].strip() if column < len(row) else ""


def _check_row_values(documents: list[DocumentContent]) -> list[Issue]:
    """Aynı kalem ve sütun, belgeler arasında farklı değer taşıyorsa bildirir."""
    cells: dict[tuple[str, str], dict[int, set[Decimal]]] = {}
    titles: dict[tuple[str, str], tuple[str, str]] = {}
    currencies: dict[tuple[str, str], dict[int, set[str]]] = {}
    for position, document in enumerate(documents):
        for _, table in _tables(document):
            name_column = _label_column(table)
            for row in table.rows:
                label = _row_label(row, name_column)
                if not label:
                    continue
                for column, (header, cell) in enumerate(zip(table.headers, row)):
                    if column == name_column or not _VALUE_COLUMNS.search(header):
                        continue
                    value = _number(cell)
                    if value is None:
                        continue
                    key = (_item_key(label), _fold(header))
                    titles.setdefault(key, (label, header))
                    cells.setdefault(key, {}).setdefault(position, set()).add(value)
                    if currency := _currency(cell) or _currency(header):
                        currencies.setdefault(key, {}).setdefault(position, set()).add(currency)

    issues = []
    for key, by_document in cells.items():
        used = currencies.get(key, {})
        if len(used) > 1 and len({frozenset(v) for v in used.values()}) > 1:
            label, header = titles[key]
            details = "; ".join(f"{documents[i].name}: {', '.join(sorted(v))}" for i, v in used.items())
            issues.append(Issue(INCONSISTENCY, f"{label} · {header} para birimi uyuşmuyor", details))
        if len(by_document) < 2 or len({frozenset(v) for v in by_document.values()}) == 1:
            continue
        label, header = titles[key]
        details = "; ".join(
            f"{documents[i].name}: {', '.join(f'{v:.2f}' for v in sorted(values))}"
            for i, values in by_document.items()
        )
        issues.append(Issue(INCONSISTENCY, f"{label} · {header} uyuşmuyor", details))
    return issues


def _money_items(document: DocumentContent) -> dict[str, str]:
    """Tutar sütunu olan tablolardaki kalemler (toplam/KDV satırları hariç)."""
    items: dict[str, str] = {}
    for _, table in _tables(document):
        if not any(_MONEY_COLUMNS.search(h) for h in table.headers):
            continue
        column = _label_column(table)
        for row in table.rows:
            label = _row_label(row, column)
            if label and not _SUMMARY_ROW.match(_fold(label)):
                items.setdefault(_item_key(label), label)
    return items


def _check_extra_items(documents: list[DocumentContent]) -> list[Issue]:
    """Bir belgede olup tutar tablosu bulunan diğerinde olmayan kalemler."""
    items = {i: found for i, d in enumerate(documents) if (found := _money_items(d))}
    if len(items) < 2:
        return []
    labels = {key: label for found in items.values() for key, label in found.items()}
    issues = []
    for key, label in labels.items():
        absent = [documents[i].name for i, found in items.items() if key not in found]
        if absent:
            present = [documents[i].name for i, found in items.items() if key in found]
            issues.append(
                Issue(
                    INCONSISTENCY,
                    f"{label}: tutar kalemi her belgede yok",
                    f"Var: {', '.join(present)}; yok: {', '.join(absent)}",
                )
            )
    return issues


def _check_duplicates(document: DocumentContent) -> list[Issue]:
    issues = []
    for place, table in _tables(document):
        seen: set[tuple[str, ...]] = set()
        for row in table.rows:
            key = tuple(_fold(cell) for cell in row)
            if key in seen and any(_number(cell) is not None for cell in row):
                issues.append(
                    Issue(
                        INCONSISTENCY,
                        f"{document.name}: satır iki kez yazılmış",
                        f"Sayfa/bölüm {place}: {' | '.join(row)}",
                    )
                )
            seen.add(key)
    return issues


def _check_line_products(document: DocumentContent) -> list[Issue]:
    """Miktar × birim fiyat, satır tutarına eşit olmalıdır."""
    issues = []
    for place, table in _tables(document):
        headers = [_fold(h) for h in table.headers]
        quantity = next((i for i, h in enumerate(headers) if "miktar" in h or "adet" in h), None)
        price = next((i for i, h in enumerate(headers) if "birim fiyat" in h), None)
        total = next(
            (i for i, h in enumerate(headers) if i != price and ("tutar" in h or "bedel" in h)),
            None,
        )
        if quantity is None or price is None or total is None:
            continue
        for row in table.rows:
            if len(row) <= max(quantity, price, total):
                continue
            values = [_number(row[i]) for i in (quantity, price, total)]
            if None in values:
                continue
            expected = values[0] * values[1]
            if abs(expected - values[2]) > Decimal("0.01"):
                issues.append(
                    Issue(
                        CALCULATION,
                        f"{document.name}: satır çarpımı tutmuyor",
                        f"Sayfa/bölüm {place}: {' | '.join(row)} (hesaplanan {expected:.2f})",
                    )
                )
    return issues


def _check_totals(document: DocumentContent) -> list[Issue]:
    """Ara toplam, KDV ve (genel) toplam satırlarını üstteki kalemlerle doğrular."""
    issues = []
    for place, table in _tables(document):
        name_column = _label_column(table)
        for column, header in enumerate(table.headers):
            if column == name_column or not _MONEY_COLUMNS.search(header):
                continue
            items = tax = discount = Decimal(0)
            has_items = False
            for row in table.rows:
                if column >= len(row):
                    continue
                value = _number(row[column])
                if value is None:
                    continue
                label = _fold(" ".join(row[:column])) or _fold(_row_label(row, name_column))
                name = _fold(_row_label(row, name_column)).rstrip(":")
                expected = None
                if name.startswith("ara toplam"):
                    expected, what = items, "ara toplam"
                elif name.startswith("kdv"):
                    rate = re.search(r"%\s*(\d+)|(\d+)\s*%", label)
                    if rate:
                        base = items - discount
                        expected, what = base * int(rate[1] or rate[2]) / 100, "KDV"
                    tax += value
                elif name.startswith(("iskonto", "indirim")):
                    discount += abs(value)
                elif name in _TOTAL_LABELS:
                    expected, what = items - discount + tax, "toplam"
                else:
                    items += value
                    has_items = True
                if expected is not None and has_items and abs(value - expected) > Decimal("0.05"):
                    issues.append(
                        Issue(
                            CALCULATION,
                            f"{document.name}: {what} tutmuyor",
                            f"Sayfa/bölüm {place}: yazan {value:.2f}, hesaplanan {expected:.2f}",
                        )
                    )
    return issues


def _check_contract_numbers(documents: list[DocumentContent]) -> list[Issue]:
    numbers = {
        d.name: sorted(
            {
                e.normalized_value
                for e in d.entities
                if e.entity_type == EntityType.DOCUMENT_NUMBER
                and "sözleşme" in _fold(e.source.excerpt)
            }
        )
        for d in documents
    }
    present = {name: values for name, values in numbers.items() if values}
    if len({tuple(v) for v in present.values()}) < 2:
        return []
    details = "; ".join(f"{name}: {', '.join(v)}" for name, v in present.items())
    return [Issue(INCONSISTENCY, "Sözleşme numaraları farklı", details)]


def _check_iban(documents: list[DocumentContent]) -> list[Issue]:
    """Belgelerde ortak IBAN yoksa uyarır (yanlış hesaba ödeme riski)."""
    found = {
        d.name: {e.normalized_value for e in d.entities if e.entity_type == EntityType.IBAN}
        for d in documents
    }
    present = {name: values for name, values in found.items() if values}
    if len(present) < 2 or set.intersection(*present.values()):
        return []
    details = "; ".join(f"{n}: {', '.join(sorted(v))}" for n, v in present.items())
    return [Issue(INCONSISTENCY, "IBAN numaraları farklı", details)]


def _check_missing(documents: list[DocumentContent]) -> list[Issue]:
    required = (
        (EntityType.DATE, "tarih"),
        (EntityType.ORGANIZATION, "kurum adı"),
        (EntityType.DOCUMENT_NUMBER, "belge numarası"),
    )
    issues = []
    for document in documents:
        found = {e.entity_type for e in document.entities}
        for entity_type, label in required:
            if entity_type not in found:
                issues.append(
                    Issue(MISSING, f"{document.name}: {label} bulunamadı",
                          "Belgede yoksa eklenmeli; varsa elle kontrol edin.")
                )
    return issues


def detect_issues(documents: list[DocumentContent]) -> list[Issue]:
    issues = (
        _check_contract_numbers(documents)
        + _check_iban(documents)
        + _check_row_values(documents)
        + _check_text_values(documents)
        + _check_extra_items(documents)
    )
    for document in documents:
        issues.extend(_check_totals(document))
        issues.extend(_check_line_products(document))
        issues.extend(_check_duplicates(document))
    return issues + _check_missing(documents)
