"""Sol navigasyon menüsü (kurumsal koyu tema)."""

from __future__ import annotations

import html

import streamlit as st

from src.services.health_service import SystemHealthReport
from src.ui.components import render_html
from src.ui.constants import APP_BRAND_NAME, LOGO_SVG, NAV_ITEMS


# (grup başlığı veya None = doğrudan düğme, sayfalar) sırasıyla
_MENU = (
    (None, ("dashboard", "upload", "archive")),
    ("Belge Analizi", ("multi_analysis", "inconsistency", "risk", "version_diff")),
    (None, ("graph", "legal", "assistant", "writing")),
    ("Raporlar ve Ayarlar", ("reports", "settings")),
)
_MENU_CSS = """<style>
[data-testid="stSidebar"] [data-testid="stExpander"] details {background: transparent; border-color: rgba(255,255,255,.14);}
[data-testid="stSidebar"] [data-testid="stExpander"] summary,
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {color: #E2E8F0; background: transparent;}
[data-testid="stSidebar"] [data-testid="stExpander"] summary p,
[data-testid="stSidebar"] [data-testid="stExpander"] summary svg {color: #E2E8F0; fill: #E2E8F0;}
</style>"""


def _nav_button(item) -> None:
    is_active = st.session_state["active_page"] == item.key
    if st.button(
        f"{item.icon}  {item.label}",
        key=f"nav_{item.key}",
        type="primary" if is_active else "secondary",
        width="stretch",
    ) and not is_active:
        st.session_state["active_page"] = item.key
        st.rerun()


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

        render_html(_MENU_CSS)
        items = {item.key: item for item in NAV_ITEMS}
        for title, keys in _MENU:
            if title is None:
                for key in keys:
                    _nav_button(items[key])
                continue
            # Açık sayfa hangi gruptaysa o grup açık gelir.
            with st.expander(title, expanded=st.session_state["active_page"] in keys):
                for key in keys:
                    _nav_button(items[key])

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
