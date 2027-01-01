"""Sözleşme cümlelerinde 'hukuken incelenmeli' ifadelerini arayan ön tarama.

Hukuki görüş değildir: yalnızca tanımlı kalıpları arar. Uyarı çıkmaması
belgenin hukuka uygun olduğunu göstermez. Madde metinleri mevzuat/ klasöründeki
PDF'lerden okunur (mevzuat.gov.tr, 28.12.2026 tarihinde alındı).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pymupdf

MEVZUAT_DIR = Path(__file__).resolve().parents[2] / "mevzuat"
MEVZUAT_DATE = "28.12.2026"
LAW_NAMES = {
    "1475": "1475 sayılı İş Kanunu",
    "6098": "Türk Borçlar Kanunu",
    "4857": "İş Kanunu",
    "6502": "Tüketicinin Korunması Hakkında Kanun",
}
_NUMBER_WORDS = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6,
                 "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10, "oniki": 12}


@dataclass(frozen=True)
class LegalFinding:
    title: str
    sentence: str
    reason: str
    law: str
    article: int


def _fold(text: str) -> str:
    return " ".join(text.replace("İ", "i").replace("I", "ı").lower().split())


def _sentences(text: str) -> list[str]:
    joined = " ".join(text.split())
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ0-9])", joined) if s.strip()]


def _amount(sentence: str, unit: str) -> int | None:
    """'3 yıl', 'üç (3) yıl' ya da 'üç yıl' ifadesindeki sayıyı döndürür."""
    match = re.search(rf"(\d+)\s*\)?\s*{unit}\b", sentence)
    if match:
        return int(match[1])
    match = re.search(rf"\b({'|'.join(_NUMBER_WORDS)})\s+{unit}\b", sentence)
    return _NUMBER_WORDS[match[1]] if match else None


def _check(sentence: str, is_work: bool, is_consumer: bool):
    """Bir cümle için (başlık, gerekçe, kanun, madde) sonuçları üretir."""
    s = _fold(sentence)

    exempt = re.search(r"sorumlu (değil|tutulamaz|tutulmayacak|olmayacak|olmaz)", s)
    broad = re.search(r"ağır kusur|\bkast|hiçbir (şekilde|durumda|koşulda|zarar)", s)
    reserved = re.search(r"(ağır kusur|\bkast)[^.]*(hariç|dışında|saklı)", s)
    if exempt and broad and not reserved:
        yield ("Sınırsız sorumsuzluk kaydı",
               "Ağır kusur için önceden yapılan sorumsuzluk anlaşması geçersiz olabilir.",
               "6098", 115)

    if is_work:
        if re.search(r"cezai şart|ceza koşulu", s) and "işçi" in s and not re.search(
            r"karşılıklı|taraflardan|taraflar|işveren de", s
        ):
            yield ("Yalnız işçiye yüklenen ceza koşulu olabilir",
                   "Sadece işçi aleyhine konulan ceza koşulu geçersizdir.", "6098", 420)
        if "rekabet" in s and (_amount(s, "yıl") or 0) > 2:
            yield ("İki yılı aşan rekabet yasağı",
                   "Süre, özel durum ve koşullar dışında iki yılı aşamaz.", "6098", 445)
        if "deneme süresi" in s and (_amount(s, "ay") or 0) > 2:
            yield ("İki ayı aşan deneme süresi",
                   "En çok iki aydır; toplu iş sözleşmesiyle dört aya kadar çıkabilir.",
                   "4857", 15)

    if is_consumer:
        if re.search(r"tek taraflı[^.]*değiştir", s):
            yield ("Tek taraflı değişiklik yetkisi",
                   "Tüketici aleyhine dengesizlik yaratan şart haksız şart sayılabilir.",
                   "6502", 5)
        if re.search(r"cayma hakkı[^.]*(yoktur|bulunmaz|bulunmamaktadır|kullanamaz)", s):
            yield ("Cayma hakkını kaldıran ifade",
                   "Tüketicinin yasal hakkını kısıtlayan şart incelenmeli; "
                   "bazı sözleşme türlerinde istisnalar vardır.", "6502", 5)


def scan(text: str, context: str | None = None) -> list[LegalFinding]:
    """context verilirse sözleşme türü (iş, tüketici) ondan anlaşılır."""
    whole = _fold(context or text)
    is_work = "işçi" in whole and "işveren" in whole
    is_consumer = "tüketici" in whole
    findings = []
    for sentence in _sentences(text):
        for title, reason, law, article in _check(sentence, is_work, is_consumer):
            findings.append(LegalFinding(title, sentence, reason, law, article))
    return findings


@lru_cache(maxsize=None)
def _law_text(law: str) -> str:
    path = MEVZUAT_DIR / f"{law}.pdf"
    if not path.is_file():
        return ""
    with pymupdf.open(path) as pdf:
        return "\n".join(page.get_text() for page in pdf)


def article_text(law: str, article: int) -> str:
    """Kanun PDF'inden maddenin metnini döndürür; bulunamazsa boş dizge."""
    text = _law_text(law)
    start = re.search(rf"(?im)^\s*madde\s+{article}\s*[-–]", text)
    if not start:
        return ""
    end = re.search(r"(?im)^\s*madde\s+\d+\s*[-–]", text[start.end():])
    stop = start.end() + end.start() if end else len(text)
    return " ".join(text[start.start():stop].split())
