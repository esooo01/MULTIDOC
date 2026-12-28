"""Henüz geliştirilmemiş analiz ve raporlama modülleri için ortak, dürüst durum sayfası."""

from __future__ import annotations

import html

import streamlit as st

from src.services.container import ApplicationContainer
from src.ui.components import render_card_header, render_html, render_notice, render_page_header
from src.ui.constants import PLANNED_MODULES


def render_planned_module_page(container: ApplicationContainer, module_key: str) -> None:
    """Henüz tamamlanmamış bir modülün kapsamını ve gerçek veri sayısını gösterir."""
    spec = PLANNED_MODULES[module_key]
    snapshot = container.dashboard_service.get_snapshot()

    metric_value_map = {
        "multi_analysis": snapshot.analyzed_documents,
        "inconsistency": snapshot.total_inconsistencies,
        "risk": snapshot.critical_risks,
        "graph": snapshot.total_documents,
        "version_diff": snapshot.total_documents,
        "reports": snapshot.total_reports,
    }
    current_value = metric_value_map.get(module_key, 0)

    render_page_header(
        title=spec.title,
        description=spec.summary,
        badge_text=f"Geliştirme Aşamasında · {spec.target_phase}",
        badge_tone="amber",
    )

    render_notice(
        f"Bu modül henüz uygulanmamıştır ve {spec.target_phase} kapsamında geliştirilecektir. "
        "Sahte analiz sonucu üretilmemektedir; aşağıdaki sayaç doğrudan SQLite veritabanındaki "
        "gerçek kayıt sayısını gösterir.",
        tone="amber",
        icon="!",
    )

    col_main, col_side = st.columns([1.45, 0.95], gap="medium")

    with col_main:
        with st.container(border=True):
            render_card_header("Planlanan Yetenekler", spec.target_phase)
            caps_html = "".join(
                f'<div class="md-cap-item"><span class="md-cap-dot"></span><div>{html.escape(cap)}</div></div>'
                for cap in spec.capabilities
            )
            render_html(caps_html)

            st.button(
                f"Modülü Çalıştır ({spec.target_phase} ile Etkinleşecek)",
                disabled=True,
                width="stretch",
                key=f"disabled_action_{module_key}",
            )

    with col_side:
        with st.container(border=True):
            render_card_header("Mevcut Veri Durumu", "SQLite")
            st.metric(spec.metric_label, current_value)

        with st.container(border=True):
            render_card_header("Ön Koşullar", "Bağımlı aşamalar")
            deps_html = "".join(
                f'<div class="md-status-row"><span class="md-status-key">{html.escape(dep)}</span>'
                '<span class="md-badge md-badge-slate">Bekliyor</span></div>'
                for dep in spec.dependencies
            )
            render_html(deps_html)
