"""Hukuki Asistan: 3 kanunda madde arama ve şablondan Word taslağı. Hukuki görüş değildir."""

from __future__ import annotations

import math
import re
from functools import lru_cache
from io import BytesIO

from docx import Document

from src.legal.checker import LAW_NAMES, _fold, _law_text

_STOP = {"nedir", "nasıl", "için", "ile", "veya", "midir", "mıdır", "kadar", "olan", "olur",
         "hangi", "zaman", "gibi", "daha", "ben", "bir", "kaç", "var"}


def _stems(text: str) -> list[str]:
    # Türkçe ekleri kabaca atmak için kelimenin ilk 5 harfi alınır.
    return [w[:5] for w in re.findall(r"[a-zçğıöşü]+", _fold(text)) if len(w) > 2 and w not in _STOP]


@lru_cache(maxsize=1)
def articles() -> tuple[tuple[str, str, str], ...]:
    """(kanun no, madde no, metin) listesi."""
    result = []
    for law in LAW_NAMES:
        text = _law_text(law)
        heads = list(re.finditer(r"(?im)^\s*(?:ek |geçici )?madde\s+(\d+)\s*[-–]", text))
        for head, following in zip(heads, heads[1:] + [None]):
            body = text[head.start(): following.start() if following else len(text)]
            number = head[0].strip().rstrip("-– ")
            result.append((law, number, " ".join(body.split())))
    return tuple(result)


def search(question: str, limit: int = 8) -> list[tuple[str, str, str]]:
    terms = set(_stems(question))
    docs = [(a, _stems(a[2])) for a in articles()]
    if not terms or not docs:
        return []
    weight = {t: math.log(1 + len(docs) / (1 + sum(t in d for _, d in docs))) for t in terms}
    average = sum(len(d) for _, d in docs) / len(docs)
    scored = []
    for article, words in docs:
        score = 0.0
        for term in terms:
            count = words.count(term)
            if count:
                score += weight[term] * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * len(words) / average))
        if score:
            scored.append((score, article))
    scored.sort(key=lambda row: -row[0])
    return [article for _, article in scored[:limit]]


SYSTEM_PROMPT = (
    "Yalnızca verilen kanun maddelerine dayanarak Türkçe, sade ve kısa cevap ver. "
    "Her bilginin yanında kanun adını ve madde numarasını yaz. Maddeler soruyu "
    "cevaplamıyorsa bunu açıkça söyle; tahmin yürütme."
)


def build_prompt(question: str, found) -> str:
    sources = "\n\n".join(f"[{LAW_NAMES[law]} - {no}] {text}" for law, no, text in found)
    return f"SORU: {question}\n\nKANUN MADDELERİ:\n{sources}"


# Dava türü -> arabuluculuk dava şartı mı
CASE_TYPES = {
    "İşçi alacağı / işe iade": True,
    "Ticari alacak": True,
    "Tüketici uyuşmazlığı": True,
    "Kira uyuşmazlığı": True,
    "Diğer": False,
}


def build_docx(title: str, heading: str, sections: list[tuple[str, str]], signer: str) -> bytes:
    document = Document()
    document.add_paragraph(heading.upper()).alignment = 1
    document.add_paragraph(title).alignment = 1
    for label, body in sections:
        if body.strip():
            paragraph = document.add_paragraph()
            paragraph.add_run(f"{label}: ").bold = True
            paragraph.add_run(body.strip())
    document.add_paragraph(f"\nTarih: ....../....../......\nAd Soyad: {signer}\nİmza:").alignment = 2
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
