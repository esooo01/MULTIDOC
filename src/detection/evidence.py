"""Bir sorunun belgelerdeki kaynağını bulur ve farklı değerleri işaretler."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.detection.rules import MISSING, DocumentContent, Issue, _fold, _item_key, _number


@dataclass
class Evidence:
    document: str
    place: str
    cells: list[str]
    marked: list[bool]


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", _fold(text))


def _lines(document: DocumentContent):
    seen = set()
    for page in document.pages:
        place = page.page_label or f"Sayfa {page.index + 1}"
        rows = [row for table in page.tables for row in [table.headers, *table.rows]]
        rows += [line.split(" | ") for line in page.text.splitlines() if line.strip()]
        for cells in rows:
            key = tuple(_compact(c) for c in cells if c.strip())
            if key and key not in seen:
                seen.add(key)
                yield place, cells


def _targets(issue: Issue, name: str) -> list[str]:
    """Ayrıntı metninden bu belgeye ait aranacak değerler."""
    part = re.search(rf"(?:^|; ){re.escape(name)}: ([^;]+)", issue.details)
    if part:
        return [v.strip() for v in part[1].split(", ")]
    written = re.search(r"yazan (-?[\d.]+)", issue.details)
    if written:
        return [written[1]]
    row = re.search(r"Sayfa/bölüm [^:]*: (.+?)(?: \(hesaplanan [^)]*\))?$", issue.details)
    return row[1].split(" | ") if row else []


def find_evidence(issue: Issue, documents: list[DocumentContent], limit: int = 4) -> list[Evidence]:
    if issue.category == MISSING:
        return []
    named = [d for d in documents if d.name in issue.title or d.name in issue.details]
    label = _item_key(issue.title.split(" · ")[0]) if " · " in issue.title else ""
    result = []
    for document in named or documents:
        targets = _targets(issue, document.name)
        numbers = {n for t in targets if (n := _number(t)) is not None}
        texts = {_compact(t) for t in targets if len(t) > 2}
        if not targets and issue.title.endswith("her belgede yok"):
            texts = {_compact(issue.title.split(":")[0])}
        found = 0
        for place, cells in _lines(document):
            if label and label not in [_item_key(c) for c in cells]:
                continue
            marked = [
                _number(c) in numbers if numbers and _number(c) is not None
                else any(t in _compact(c) for t in texts)
                for c in cells
            ]
            # Para birimi sorunlarında hedef bir sayı değildir; kalem satırı yeterlidir.
            if any(marked) or (label and "para birimi" in issue.title):
                result.append(Evidence(document.name, place, cells, marked))
                found += 1
                if found == limit:
                    break
    return result
