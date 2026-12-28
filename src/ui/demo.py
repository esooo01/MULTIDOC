"""Demo modu: örnek belgeleri yükler, analiz eder ve sonucu açar."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.models.enums import DocumentType
from src.services.container import ApplicationContainer

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"
DEMO_FILES = (
    ("ornek_sozlesme.docx", DocumentType.CONTRACT),
    ("ornek_fatura.xlsx", DocumentType.INVOICE),
    ("ornek_teslim_tutanagi.docx", DocumentType.DELIVERY_NOTE),
)


def load_demo(container: ApplicationContainer) -> list[str]:
    """Örnek belgeleri arşivler; zaten arşivdeyse aynı kayıtları kullanır."""
    return [
        container.archive_service.archive(
            name, (DEMO_DIR / name).read_bytes(), doc_type=doc_type
        ).record.id
        for name, doc_type in DEMO_FILES
    ]


def render_demo_button(container: ApplicationContainer) -> None:
    if not st.button(
        "▶ Demoyu Çalıştır",
        type="primary",
        help="Uydurma üç örnek belge arşive eklenir ve risk analizi yapılır.",
    ):
        return
    if not all((DEMO_DIR / name).is_file() for name, _ in DEMO_FILES):
        st.error("Örnek belgeler bulunamadı. Önce şunu çalıştırın: python tools/demo_olustur.py")
        return

    with st.spinner("Örnek belgeler yükleniyor ve analiz ediliyor..."):
        ids = load_demo(container)
        result = container.risk_service.analyze(ids)
    st.session_state["risk_selected"] = ids
    st.session_state["risk_result"] = ((ids, None), result)
    st.session_state["active_page"] = "risk"
    st.rerun()
