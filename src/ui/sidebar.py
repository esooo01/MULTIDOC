"""Sol navigasyon menüsü (kurumsal koyu tema)."""

from __future__ import annotations

import html

import streamlit as st

from src.services.health_service import SystemHealthReport
from src.ui.components import render_html
from src.ui.constants import APP_BRAND_NAME, LOGO_SVG, NAV_ITEMS


def render_sidebar(health: SystemHealthReport) -> str:
    """Sol navigasyon menüsünü çizer ve seçili sayfa anahtarını döndürür."""
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "dashboard"

    with st.sidebar:
        render_html(
            f'<div class="md-sidebar-brand">'
            f'<div style="flex-shrink:0;">{LOGO_SVG}</div>'
            f'<div>'
            f'<div class="md-sidebar-brand-title">{html.escape(APP_BRAND_NAME)}</div>'
            f'<div class="md-sidebar-brand-sub">Belge Doğrulama Platformu</div>'
            f'</div>'
            f'</div>'
        )

        current_group: str | None = None
        for item in NAV_ITEMS:
            if item.group != current_group:
                current_group = item.group
                st.markdown(
                    f'<div class="md-nav-group">{html.escape(current_group)}</div>',
                    unsafe_allow_html=True,
                )

            is_active = st.session_state["active_page"] == item.key
            button_label = f"{item.icon}  {item.label}"
            if st.button(
                button_label,
                key=f"nav_{item.key}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                if not is_active:
                    st.session_state["active_page"] = item.key
                    st.rerun()

        st.toggle("Gece modu", key="dark_mode")

        db_dot = "md-dot-ok" if health.database_ok else "md-dot-err"
        db_text = "Bağlı" if health.database_ok else "Hata"
        ai_dot = "md-dot-ok" if health.ai_configured else "md-dot-warn"
        ai_text = health.ai_provider.upper() if health.ai_configured else "Çevrimdışı"

        render_html(
            f'<div class="md-sidebar-footer">'
            f'<div class="md-sidebar-footer-row">'
            f'<span>Veritabanı</span>'
            f'<span style="color:#E2E8F0;font-weight:600;"><span class="{db_dot}"></span>{db_text}</span>'
            f'</div>'
            f'<div class="md-sidebar-footer-row">'
            f'<span>AI Motoru</span>'
            f'<span style="color:#E2E8F0;font-weight:600;"><span class="{ai_dot}"></span>{html.escape(ai_text)}</span>'
            f'</div>'
            f'<div class="md-sidebar-footer-row">'
            f'<span>Sürüm</span>'
            f'<span style="color:#CBD5E1;font-weight:600;">{html.escape(health.app_version.split("-")[0])}</span>'
            f'</div>'
            f'</div>'
        )

    return str(st.session_state["active_page"])
