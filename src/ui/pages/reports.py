"""Analiz Raporları sayfası."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.services.comparison_service import MAX_DOCUMENTS, MIN_DOCUMENTS
from src.services.container import ApplicationContainer
from src.services.report_service import create_report
from src.ui.templates import render_template_manager, select_template
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


def render_reports_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Analiz Raporları",
        description="Seçilen belgelerin risk analizini PDF olarak verir.",
        badge_text="PDF",
        badge_tone="green",
    )
    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    report_tab, history_tab, template_tab = st.tabs(["Rapor", "Analiz Geçmişi", "Belge Şablonları"])
    with report_tab:
        _render_report_tab(container, records)
    with history_tab:
        _render_history_tab(container, records)
    with template_tab:
        render_template_manager(container)


def _render_history_tab(container: ApplicationContainer, records: dict) -> None:
    text = st.text_input("Ara (analiz başlığı veya belge adı)")
    runs = {run.id: run for run in container.analysis_repo.search(text.strip())}
    if not runs:
        st.caption("Eşleşen analiz yok.")
        return
    run_id = st.selectbox(
        "Analiz oturumu",
        list(runs),
        format_func=lambda key: f"{runs[key].created_at[:16].replace('T', ' ')} · {runs[key].title}",
    )
    run = runs[run_id]
    st.write("Belgeler:")
    for document_id in run.document_ids:
        if document_id in records:
            st.text(records[document_id].original_filename)
    for item in container.finding_repo.list_by_run(run_id):
        st.text(f"Bulgu: {item.title}")
    for item in container.missing_item_repo.list_by_run(run_id):
        st.text(f"Eksik: {item.requirement_name}")

    confirmed = st.checkbox("Bu analizi ve ona bağlı raporları silmek istiyorum", key=f"confirm_{run_id}")
    if st.button("Analizi Sil", disabled=not confirmed):
        for path in container.analysis_repo.delete(run_id):
            Path(path).unlink(missing_ok=True)
        st.rerun()


def _render_report_tab(container: ApplicationContainer, records: dict) -> None:
    if len(records) < MIN_DOCUMENTS:
        render_empty_state("Rapor için en az iki belge gerekli", "Belge Yükleme sayfasından belge kaydedin.")
    else:
        selected = st.multiselect(
            "Rapora alınacak belgeler",
            options=list(records),
            format_func=lambda key: document_label(records[key]),
            max_selections=MAX_DOCUMENTS,
        )
        template = select_template(container, "report_template")
        if st.button("PDF Raporu Oluştur", type="primary", disabled=len(selected) < MIN_DOCUMENTS):
            create_report(container, selected, template)
            st.success("Rapor oluşturuldu.")

    with st.container(border=True):
        render_card_header("Rapor Geçmişi", "En yeni üstte")
        history = container.report_repo.list_recent()
        if not history:
            st.caption("Henüz rapor oluşturulmadı.")
        for report in history:
            path = Path(report.file_path)
            if not path.is_file():
                st.caption(f"{path.name}: dosya bulunamadı.")
                continue
            st.download_button(
                f"İndir: {path.name}",
                data=path.read_bytes(),
                file_name=path.name,
                mime="application/pdf",
                key=f"report_{report.id}",
            )
            st.caption(f"SHA-256: {report.sha256}")
