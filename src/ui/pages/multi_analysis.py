"""Çoklu Belge Analizi sayfası — ortak ve farklı bilgiler."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.comparison.matcher import MatchRow
from src.models.enums import EntityType
from src.services.comparison_service import MAX_DOCUMENTS, MIN_DOCUMENTS
from src.services.container import ApplicationContainer
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


def render_multi_analysis_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Çoklu Belge Analizi",
        description="Belgelerdeki ortak ve yalnızca tek belgede geçen bilgileri karşılaştırın.",
        badge_text="Kural Tabanlı",
        badge_tone="green",
    )

    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if len(records) < MIN_DOCUMENTS:
        render_empty_state(
            "Karşılaştırma için en az iki belge gerekli",
            "Belge Yükleme sayfasından belge kaydedin.",
        )
        return

    selected = st.multiselect(
        "Karşılaştırılacak belgeler",
        options=list(records),
        format_func=lambda key: (
            f"{document_label(records[key])} [{records[key].doc_type.label_tr}]"
        ),
        max_selections=MAX_DOCUMENTS,
    )
    if st.button("Karşılaştır", type="primary", disabled=len(selected) < MIN_DOCUMENTS):
        rows = container.comparison_service.compare(selected)
        st.session_state["comparison"] = (selected, rows)

    saved = st.session_state.get("comparison")
    # Seçim değiştiyse eski sonuç gösterilmez.
    if not saved or saved[0] != selected:
        return
    rows = saved[1]

    names = {
        key: f"{records[key].original_filename} ({key[:4]})" for key in selected
    }
    shared = [r for r in rows if r.document_count > 1]
    single = [r for r in rows if r.document_count == 1]

    cols = st.columns(3)
    cols[0].metric("Belge", len(selected))
    cols[1].metric("Ortak Bilgi", len(shared))
    cols[2].metric("Tek Belgede", len(single))

    for title, group in (("Ortak Bilgiler", shared), ("Yalnızca Tek Belgede Geçenler", single)):
        with st.container(border=True):
            render_card_header(title, f"{len(group)} kayıt")
            if group:
                st.dataframe(_to_frame(group, names), width="stretch", hide_index=True)
            else:
                st.caption("Kayıt yok.")


def _to_frame(rows: list[MatchRow], names: dict[str, str]) -> pd.DataFrame:
    data = []
    for row in rows:
        kind = row.entity_type.label_tr
        first = next(iter(row.found_in.values()))[0]
        if row.entity_type == EntityType.OTHER and first.attributes.get("kind") == "email":
            kind = "E-posta"
        line = {"Tür": kind, "Değer": row.value}
        for document_id, name in names.items():
            found = row.found_in.get(document_id)
            line[name] = _location(found[0]) if found else "—"
        data.append(line)
    return pd.DataFrame(data)


def _location(entity) -> str:
    source = entity.source
    if source.page_number is not None:
        return f"✓ Sayfa {source.page_number}"
    return f"✓ {source.sheet_name or source.section or ''}".strip()
