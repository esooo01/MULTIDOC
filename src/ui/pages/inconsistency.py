"""Tutarsızlık Tespiti sayfası."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.detection.rules import MISSING, Issue
from src.services.comparison_service import MAX_DOCUMENTS, MIN_DOCUMENTS
from src.services.container import ApplicationContainer
from src.ui.evidence import render_evidence
from src.ui.templates import select_template
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


def render_inconsistency_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Tutarsızlık Tespiti",
        description="Belgeler arası çelişkileri, hesap hatalarını ve eksik bilgileri bulun.",
        badge_text="Kural Tabanlı",
        badge_tone="green",
    )

    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if len(records) < MIN_DOCUMENTS:
        render_empty_state(
            "Kontrol için en az iki belge gerekli", "Belge Yükleme sayfasından belge kaydedin."
        )
        return

    selected = st.multiselect(
        "Kontrol edilecek (birbiriyle ilişkili) belgeler",
        options=list(records),
        format_func=lambda key: f"{document_label(records[key])}",
        max_selections=MAX_DOCUMENTS,
    )
    template = select_template(container, "issue_template")
    if st.button("Kontrol Et", type="primary", disabled=len(selected) < MIN_DOCUMENTS):
        st.session_state["issues"] = (selected, container.comparison_service.detect(selected))

    _render_semantic(container, selected)

    saved = st.session_state.get("issues")
    if not saved or saved[0] != selected:
        return
    issues = saved[1] + [
        Issue(MISSING, title, details)
        for title, details in container.risk_service.missing_required(selected, template)
    ]

    if not issues:
        st.success("Tanımlı kurallara göre sorun bulunamadı.")
        return

    with st.container(border=True):
        render_card_header("Bulunan Sorunlar", f"{len(issues)} kayıt")
        st.dataframe(
            pd.DataFrame(
                [{"Tür": i.category, "Sorun": i.title, "Ayrıntı": i.details} for i in issues]
            ),
            width="stretch",
            hide_index=True,
        )
    render_evidence(issues, container.comparison_service.load_documents(selected))


def _render_semantic(container: ApplicationContainer, selected: list[str]) -> None:
    """Cümle düzeyindeki çelişkiler (Aşama 7)."""
    if container.llm_provider.is_available or container.embedding_provider.is_available:
        st.caption("Yapay zekâ sağlayıcısı ayarlı: belge cümleleri bu sağlayıcıya gönderilir.")
    else:
        st.caption("Yapay zekâ ayarlı değil: analiz bilgisayarınızda basit kurallarla yapılır.")

    if st.button("Anlamsal Analiz", disabled=len(selected) < MIN_DOCUMENTS):
        with st.spinner("Cümleler karşılaştırılıyor..."):
            result = container.comparison_service.analyze_semantic(selected)
        st.session_state["semantic"] = (selected, result)

    saved = st.session_state.get("semantic")
    if not saved or saved[0] != selected:
        return
    result = saved[1]

    if result.warning:
        st.warning(result.warning)
    with st.container(border=True):
        render_card_header("Anlamsal Çelişkiler", f"{len(result.findings)} bulgu")
        if not result.findings:
            st.caption("Çelişen cümle bulunamadı.")
        for finding in result.findings:
            st.text(f"{finding.title} (güven %{finding.confidence * 100:.0f})")
            for source in finding.sources:
                st.text(f"  {source.document_name}: {source.excerpt}")
