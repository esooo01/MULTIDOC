"""Zorunlu belge şablonları: yönetim bölümü ve seçim kutusu."""

from __future__ import annotations

import streamlit as st

from src.models.enums import DocumentType
from src.services.container import ApplicationContainer
from src.ui.components import render_card_header


def select_template(container: ApplicationContainer, key: str) -> str | None:
    """Analizde kullanılacak şablonu seçtirir; şablon kullanmamak da mümkündür."""
    names = sorted({r["profile_name"] for r in container.requirement_repo.list_all()})
    return st.selectbox(
        "Zorunlu belge şablonu (isteğe bağlı)",
        names,
        index=None,
        placeholder="Şablon kullanma",
        key=key,
    )


def render_template_manager(container: ApplicationContainer) -> None:
    with st.container(border=True):
        render_card_header("Zorunlu Belge Şablonları", "Eksik belge denetimi için")
        name = st.text_input("Şablon adı (ör. Satın alma dosyası)", key="tpl_name").strip()
        types = st.multiselect(
            "Zorunlu belge türleri",
            [t for t in DocumentType if t != DocumentType.OTHER],
            format_func=lambda t: t.label_tr,
            key="tpl_types",
        )
        if st.button("Şablona Ekle", disabled=not (name and types)):
            existing = container.requirement_repo.list_mandatory_map(profile_name=name)
            for doc_type in types:
                if doc_type not in existing:
                    container.requirement_repo.add(profile_name=name, doc_type=doc_type)
            st.rerun()
        for item in container.requirement_repo.list_all():
            left, right = st.columns([5, 1])
            left.text(f"{item['profile_name']}: {item['doc_type'].label_tr}")
            if right.button("Sil", key=f"tpl_del_{item['id']}"):
                container.requirement_repo.delete(item["id"])
                st.rerun()
