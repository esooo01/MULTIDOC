"""Sürüm Karşılaştırma sayfası."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.comparison.version_diff import diff_rows, value_changes
from src.services.container import ApplicationContainer
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


_ROW_COLORS = {"Eklendi": "#DCFCE7", "Silindi": "#FEE2E2", "Değişti": "#FEF9C3"}


def _row_style(row: pd.Series) -> list[str]:
    color = _ROW_COLORS.get(row["Durum"], "#FFFFFF")
    return [f"background-color: {color}; color: #1E293B"] * len(row)


def render_version_diff_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Sürüm Karşılaştırma",
        description="Bir belgenin eski ve yeni halindeki farkları gösterir.",
        badge_text="Satır Bazlı",
        badge_tone="green",
    )
    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if len(records) < 2:
        render_empty_state(
            "İki belge sürümü gerekli", "Belge Yükleme sayfasından iki sürümü de kaydedin."
        )
        return

    def label(key: str) -> str:
        return f"{document_label(records[key])}"

    columns = st.columns(2)
    old_id = columns[0].selectbox("Eski sürüm", list(records), index=None, format_func=label)
    new_id = columns[1].selectbox("Yeni sürüm", list(records), index=None, format_func=label)
    if not old_id or not new_id:
        st.info("İki sürümü de seçin.")
        return
    if old_id == new_id:
        st.warning("Farklı iki belge seçin.")
        return

    old, new = container.comparison_service.load_documents([old_id, new_id])
    rows, values = diff_rows(old, new), value_changes(old, new)
    if not rows:
        st.success("Okunan metinde fark bulunamadı.")
        return

    for column, kind in zip(st.columns(3), ("Eklendi", "Silindi", "Değişti")):
        column.metric(kind, sum(row["Durum"] == kind for row in rows))
    if values:
        with st.container(border=True):
            render_card_header("Değişen Değerler", "Tutar, tarih ve IBAN")
            st.dataframe(pd.DataFrame(values), width="stretch", hide_index=True)
    with st.container(border=True):
        render_card_header("Satır Farkları", f"{len(rows)} fark")
        st.dataframe(
            pd.DataFrame(rows).style.apply(_row_style, axis=1), width="stretch", hide_index=True
        )
