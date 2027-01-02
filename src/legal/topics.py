"""Sık sorulan konular için elle belirlenmiş madde eşlemesi.

Günlük dildeki soru ("fazla mesai") ile kanun dili ("fazla çalışma") farklı
olduğundan kelime araması bu konularda maddeyi kaçırıyor. Liste yalnızca
aşağıdaki konuları kapsar.
"""
from __future__ import annotations

import re

# (soru kalıpları: hepsi eşleşmeli, [(kanun, madde no)])
TOPICS: tuple[tuple[tuple[str, ...], tuple[tuple[str, int], ...]], ...] = (
    (("kıdem tazminat",), (("1475", 14),)),
    (("ihbar|bildirim süre|bildirim öneli",), (("4857", 17),)),
    (("fazla mesai|fazla çalışma",), (("4857", 41),)),
    (("yıllık izin|yıllık ücretli izin",), (("4857", 53),)),
    (("deneme süre",), (("4857", 15),)),
    (("haftalık çalışma|haftada kaç saat",), (("4857", 63),)),
    (("işe iade|haksız.*(çıkar|kov|fesh|fesih)|(işten|iş yerinden).*(çıkar|kov|atıl)",),
     (("4857", 18), ("4857", 20), ("4857", 21), ("4857", 17))),
    (("kira", "öde(me|mez|mi|yem)|temerrüt|gecik|borcu"), (("6098", 315),)),
    (("kira|ev sahibi", "tahliye|(evden|kiracı).*(çıkar|boşalt)"),
     (("6098", 350), ("6098", 352), ("6098", 347))),
    (("kira|ev sahibi|kiracı", r"\bzam(?!an)|artış|art[ıi]r|arttır|yüksel"), (("6098", 344),)),
    (("ayıplı|arızalı|bozuk çık|kusurlu (mal|ürün)",),
     (("6502", 11), ("6502", 8), ("6502", 10), ("6502", 12))),
    (("cayma|internetten.*iade|mesafeli",), (("6502", 48),)),
    (("zamanaşımı",), (("6098", 146), ("6098", 147))),
    (("rekabet yasağı",), (("6098", 444), ("6098", 445))),
)


def fold(text: str) -> str:
    return " ".join(text.replace("İ", "i").replace("I", "ı").lower().split())


def topic_articles(question: str) -> list[tuple[str, int]]:
    """Sorunun konusuna ait (kanun, madde) listesi. Açık atıfta boş döner."""
    q = fold(question)
    if re.search(r"madde\s*\d|\d\s*\.?\s*madde|\bm\.\s*\d|sayılı", q):
        return []
    found: list[tuple[str, int]] = []
    for patterns, articles in TOPICS:
        if all(re.search(p, q) for p in patterns):
            found += [a for a in articles if a not in found]
    return found
