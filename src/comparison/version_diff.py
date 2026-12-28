"""Bir belgenin eski ve yeni sürümünü karşılaştırır (Aşama 10)."""

from __future__ import annotations

from difflib import SequenceMatcher

from src.detection.rules import DocumentContent
from src.models.enums import EntityType

ADDED, REMOVED, CHANGED = "Eklendi", "Silindi", "Değişti"
_TRACKED = (EntityType.AMOUNT, EntityType.DATE, EntityType.IBAN)


_SIMILAR = 0.6


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def lines_of(document: DocumentContent) -> list[str]:
    """Metin satırları ve metinde bulunmayan tablo satırları."""
    lines: list[str] = []
    for page in document.pages:
        lines += [" ".join(x.split()) for x in page.text.splitlines() if x.strip()]
        for table in page.tables:
            for row in [table.headers, *table.rows]:
                cells = [" ".join(str(c).split()) for c in row if str(c).strip()]
                if any(cell not in page.text for cell in cells):
                    lines.append(" | ".join(cells))
    return lines


def diff_rows(old: DocumentContent, new: DocumentContent) -> list[dict[str, str]]:
    before, after = lines_of(old), lines_of(new)
    rows: list[dict[str, str]] = []
    matcher = SequenceMatcher(a=before, b=after, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        unused = list(after[j1:j2])
        for left in before[i1:i2]:
            # Yalnızca birbirine benzeyen satırlar "Değişti" sayılır.
            right = max(unused, key=lambda x: _similarity(left, x), default="")
            if right and _similarity(left, right) >= _SIMILAR:
                unused.remove(right)
                rows.append({"Durum": CHANGED, "Eski sürüm": left, "Yeni sürüm": right})
            else:
                rows.append({"Durum": REMOVED, "Eski sürüm": left, "Yeni sürüm": ""})
        rows += [{"Durum": ADDED, "Eski sürüm": "", "Yeni sürüm": x} for x in unused]
    return rows


def value_changes(old: DocumentContent, new: DocumentContent) -> list[dict[str, str]]:
    """Kaybolan ve yeni gelen tutar, tarih ve IBAN değerleri."""
    rows = []
    for kind in _TRACKED:
        a = {e.normalized_value: e.raw_value for e in old.entities if e.entity_type == kind}
        b = {e.normalized_value: e.raw_value for e in new.entities if e.entity_type == kind}
        removed = [a[k] for k in sorted(a.keys() - b.keys())]
        added = [b[k] for k in sorted(b.keys() - a.keys())]
        if removed or added:
            rows.append(
                {"Tür": kind.label_tr, "Kaldırılan": ", ".join(removed), "Yeni": ", ".join(added)}
            )
    return rows
