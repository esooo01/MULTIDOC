"""Streamlit uygulama kabuğu: sayfa yapılandırması, CSS, yönlendirme ve hata yönetimi."""

from __future__ import annotations

import streamlit as st

from src.core.exceptions import AppError
from src.services.container import ApplicationContainer
from src.ui.constants import APP_BRAND_NAME, PLANNED_MODULES
from src.ui.pages import (
    render_archive_page,
    render_dashboard_page,
    render_planned_module_page,
    render_settings_page,
    render_upload_page,
)
from src.ui.pages.inconsistency import render_inconsistency_page
from src.ui.pages.graph import render_graph_page
from src.ui.pages.reports import render_reports_page
from src.ui.pages.risk import render_risk_page
from src.ui.pages.legal import render_legal_page
from src.ui.pages.assistant import render_assistant_page, render_writing_page
from src.ui.pages.multi_analysis import render_multi_analysis_page
from src.ui.pages.version_diff import render_version_diff_page
from src.ui.sidebar import render_sidebar
from src.ui.styles import inject_global_styles


def run_ui(container: ApplicationContainer) -> None:
    """MULTIDOC AI Streamlit arayüzünü başlatır ve sayfa yönlendirmesini yürütür."""
    st.set_page_config(
        page_title=f"{APP_BRAND_NAME} — Çoklu Belge Doğrulama",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_global_styles()

    try:
        health = container.health_service.check()
        active_page = render_sidebar(health)

        with st.container(key=f"md_page_{active_page}"):
            if active_page == "dashboard":
                render_dashboard_page(container, health)
            elif active_page == "upload":
                render_upload_page(container)
            elif active_page == "archive":
                render_archive_page(container)
            elif active_page == "multi_analysis":
                render_multi_analysis_page(container)
            elif active_page == "inconsistency":
                render_inconsistency_page(container)
            elif active_page == "risk":
                render_risk_page(container)
            elif active_page == "legal":
                render_legal_page(container)
            elif active_page == "writing":
                render_writing_page()
            elif active_page == "assistant":
                render_assistant_page(container)
            elif active_page == "graph":
                render_graph_page(container)
            elif active_page == "version_diff":
                render_version_diff_page(container)
            elif active_page == "reports":
                render_reports_page(container)
            elif active_page == "settings":
                render_settings_page(container, health)
            elif active_page in PLANNED_MODULES:
                render_planned_module_page(container, active_page)
            else:
                render_dashboard_page(container, health)

    except AppError as exc:
        container.logger.error("Arayüz uygulama hatası [%s]: %s", exc.error_code, exc.message)
        st.error(f"İşlem sırasında bir hata oluştu ({exc.error_code}): {exc.message}")
    except Exception as exc:
        container.logger.exception("Arayüzde beklenmeyen hata oluştu.")
        st.error(f"Beklenmeyen bir sistem hatası oluştu: {type(exc).__name__}. Ayrıntılar log dosyasına kaydedildi.")
