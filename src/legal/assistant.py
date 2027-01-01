"""Hukuki Asistan: yerel mevzuat korpusunda arama ve Word taslağı üretimi.

Bu modül yalnızca projeye eklenmiş kaynakları arar. Kapsamın tüm Türk mevzuatını
 içerdiğini veya çıktının hukuki görüş olduğunu iddia etmez.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document

from src.legal.checker import LAW_NAMES
from src.legal.corpus import corpus_status, import_project_pdfs, search_articles

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CORPUS_DB = PROJECT_ROOT / "data" / "mevzuat.db"


def _ensure_corpus_ready() -> None:
    """İlk kullanımda veya veritabanında eksik kaynak varsa PDF'lerden oluşturur."""
    status = corpus_status(CORPUS_DB)
    expected_sources = {
        path.stem for path in (PROJECT_ROOT / "mevzuat").glob("*.pdf")
        if path.stem.isdigit()
    }
    loaded_laws = {str(row["law_no"]) for row in status}
    if not CORPUS_DB.exists() or expected_sources - loaded_laws:
        imported = import_project_pdfs(PROJECT_ROOT, CORPUS_DB)
        if not imported:
            raise RuntimeError(
                "Mevzuat veri tabanı oluşturulamadı. Proje kökündeki mevzuat/ "
                "klasöründe desteklenen PDF kaynakları bulunamadı."
            )
        status = corpus_status(CORPUS_DB)
    if not status:
        raise RuntimeError("Mevzuat veri tabanında aranabilir madde kaydı bulunamadı.")


def search(question: str, limit: int = 8) -> list[tuple[str, str, str]]:
    """Mevzuat SQLite/FTS5 veri tabanında arar.

    Dönüş biçimi mevcut Streamlit arayüzüyle uyumludur:
    (mevzuat numarası, madde numarası, madde metni).
    """
    if not question or not question.strip():
        return []
    _ensure_corpus_ready()
    rows = search_articles(CORPUS_DB, question, limit=limit)
    return [
        (str(row["law_no"]), str(row["article_no"]), str(row["article_text"]))
        for row in rows
    ]


SYSTEM_PROMPT = (
    "Yalnızca verilen mevzuat maddelerine dayanarak Türkçe, sade ve kısa cevap ver. "
    "Her hukuki iddianın yanında mevzuat adını ve madde numarasını belirt. "
    "Kaynak maddeler soruyu cevaplamıyorsa bunu açıkça söyle; tahmin yürütme, "
    "başka madde veya karar uydurma. Verilen metinlerin yürürlük durumunun ayrıca "
    "doğrulanması gerektiğini belirt."
)


def build_prompt(question: str, found) -> str:
    sources = "\n\n".join(
        f"[{LAW_NAMES.get(law, f'{law} sayılı mevzuat')} - {number}] {text}"
        for law, number, text in found
    )
    return f"SORU: {question}\n\nSAĞLANAN MEVZUAT KAYNAKLARI:\n{sources}"


# Dava türü -> arabuluculuk dava şartı mı (mevcut deneme arayüzünün seçenekleri)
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
