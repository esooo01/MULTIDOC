"""Hukuki Asistan: yerel ve incelemeden geçmiş mevzuat kaynaklarında arama."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import sqlite3

from docx import Document

from src.legal.checker import LAW_NAMES
from src.legal.corpus import corpus_status, import_project_pdfs, search_articles
from src.legal.approved_legislation import format_search_result, search_approved_legislation

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CORPUS_DB = PROJECT_ROOT / "data" / "mevzuat.db"


def _legacy_corpus_status() -> list[dict]:
    """Aşama 5'in oluşturduğu DB'de eski korpus tabloları henüz yoksa güvenle boş döner."""
    if not CORPUS_DB.exists():
        return []
    with sqlite3.connect(CORPUS_DB) as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='laws'"
        ).fetchone()
    return corpus_status(CORPUS_DB) if exists else []


def _ensure_corpus_ready() -> None:
    """İlk kullanımda veya veritabanında eksik kaynak varsa PDF'lerden oluşturur."""
    status = _legacy_corpus_status()
    expected_sources = {
        path.stem for path in (PROJECT_ROOT / "mevzuat").glob("*.pdf")
        if path.stem.isdigit()
    }
    loaded_laws = {str(row["law_no"]) for row in status}
    if not CORPUS_DB.exists() or expected_sources - loaded_laws:
        imported = import_project_pdfs(PROJECT_ROOT, CORPUS_DB)
        if not imported and not status:
            raise RuntimeError(
                "Mevzuat veri tabanı oluşturulamadı. Proje kökündeki mevzuat/ "
                "klasöründe desteklenen PDF kaynakları bulunamadı."
            )
    if not _legacy_corpus_status() and not _has_approved_archive():
        raise RuntimeError("Aranabilir ve onaylı mevzuat kaydı bulunamadı.")


def _has_approved_archive() -> bool:
    if not CORPUS_DB.exists():
        return False
    try:
        # Onaylı arşiv tablosunu kontrol et; bekleyen kayıtlar arama için yeterli değildir.
        with sqlite3.connect(CORPUS_DB) as conn:
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='legislation_versions'"
            ).fetchone()
            if not row:
                return False
            approved = conn.execute(
                "SELECT 1 FROM legislation_versions WHERE review_status='approved' LIMIT 1"
            ).fetchone()
        return approved is not None
    except Exception:
        return False


def search(question: str, limit: int = 8) -> list[tuple[str, str, str]]:
    """Eski üç kanun korpusu + inceleme sonrası onaylanan mevzuatı birlikte arar."""
    if not question or not question.strip():
        return []
    _ensure_corpus_ready()
    legacy_rows = search_articles(CORPUS_DB, question, limit=limit)
    approved_rows = search_approved_legislation(CORPUS_DB, question, limit=limit)

    # Onaylı, sürüm bilgisi olan resmî kayıtlar aynı madde için önceliklidir.
    combined: list[tuple[str, str, str]] = [format_search_result(row) for row in approved_rows]
    combined.extend(
        (str(row["law_no"]), str(row["article_no"]), str(row["article_text"]))
        for row in legacy_rows
    )
    unique: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for law, article_no, text in combined:
        key = (law.casefold(), re.sub(r"\s+", "", article_no).casefold())
        if key in seen:
            continue
        seen.add(key)
        unique.append((law, article_no, text))
        if len(unique) >= limit:
            break
    return unique


SYSTEM_PROMPT = (
    "Yalnızca sağlanan mevzuat kaynaklarına dayanarak Türkçe, sade ve kısa cevap ver. "
    "Her hukuki iddianın yanında mevzuat adını ve madde numarasını belirt. "
    "Kaynak maddeler soruyu cevaplamıyorsa bunu açıkça söyle; tahmin yürütme, "
    "başka madde veya karar uydurma. Onaylı kaynağın türünü, URL'sini ve sürüm bilgisini "
    "koru. Sağlanan kaynakların dışında güncel hukuk bilgisi varsayma."
)


def build_prompt(question: str, found) -> str:
    sources = []
    for law, number, text in found:
        if law in LAW_NAMES:
            label = LAW_NAMES[law]
        elif law.isdigit():
            label = f"{law} sayılı mevzuat"
        else:
            label = law
        sources.append(f"[{label} - {number}]\n{text}")
    return f"SORU: {question}\n\nSAĞLANAN MEVZUAT KAYNAKLARI:\n" + "\n\n".join(sources)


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
    document.add_paragraph(
        f"\nTarih: ....../....../......\nAd Soyad: {signer}\nİmza:"
    ).alignment = 2
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
