"""Ayarlar ve Sistem Bilgisi sayfası — güvenli, salt okunur yapılandırma görünümü."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from src.services.container import ApplicationContainer
from src.services.health_service import SystemHealthReport
from src.ui.components import render_card_header, render_html, render_notice, render_page_header


def render_settings_page(container: ApplicationContainer, health: SystemHealthReport) -> None:
    """Aktif ortam yapılandırmasını (gizli anahtarları göstermeden) ve paket durumunu listeler."""
    cfg = container.config

    render_page_header(
        title="Ayarlar ve Sistem Bilgisi",
        description="Çalışma zamanı yapılandırması, güvenlik sınırları, AI/OCR durumu ve kurulu paketler.",
        badge_text="Salt Okunur Görünüm",
        badge_tone="blue",
    )

    render_notice(
        "Güvenlik gereği API anahtarları yalnızca ortam değişkenleri (.env) üzerinden yönetilir "
        "ve bu ekranda asla açık metin olarak gösterilmez. Kalıcı ayar düzenleme ekranı ilerleyen aşamalarda eklenecektir.",
        tone="info",
        icon="ℹ",
    )

    col_left, col_right = st.columns(2, gap="medium")

    with col_left:
        with st.container(border=True):
            render_card_header("Uygulama & Güvenlik Ayarları", f"Ortam: {cfg.app_env}")
            rows = [
                ("Uygulama Sürümü", cfg.app_version),
                ("Log Seviyesi", cfg.log_level),
                ("İzin Verilen Uzantılar", ", ".join(ext.upper() for ext in cfg.allowed_extensions)),
                ("Maks. Dosya Boyutu", f"{cfg.max_file_size_mb} MB"),
                ("Maks. Toplu Yükleme", f"{cfg.max_files_per_batch} belge"),
                ("ZIP Açılmış Boyut Limiti", f"{cfg.max_uncompressed_zip_mb} MB"),
            ]
            render_html(
                "".join(
                    f'<div class="md-status-row"><span class="md-status-key">{html.escape(k)}</span>'
                    f'<span class="md-status-val">{html.escape(v)}</span></div>'
                    for k, v in rows
                )
            )

    with col_right:
        with st.container(border=True):
            render_card_header("Yapay Zekâ & OCR Durumu", "Mevcut yapılandırma")
            llm_mode = (
                f"Etkin ({container.llm_provider.provider_name.upper()})"
                if container.llm_provider.is_available
                else "Çevrimdışı Fallback"
            )
            rows = [
                ("LLM Sağlayıcı", cfg.llm_provider.upper()),
                ("LLM Durumu", llm_mode),
                ("LLM API Anahtarı", "Tanımlı (gizli)" if cfg.llm_api_key else "Tanımlanmamış"),
                ("LLM Modeli", cfg.llm_model or "Belirtilmedi"),
                ("Embedding Sağlayıcı", cfg.embedding_provider.upper()),
                ("Embedding Modeli", cfg.embedding_model or "Belirtilmedi"),
                ("OCR Durumu", "Etkin" if cfg.ocr_enabled else "Devre Dışı"),
                ("OCR Dili", cfg.ocr_language),
            ]
            render_html(
                "".join(
                    f'<div class="md-status-row"><span class="md-status-key">{html.escape(k)}</span>'
                    f'<span class="md-status-val">{html.escape(v)}</span></div>'
                    for k, v in rows
                )
            )

    with st.container(border=True):
        render_card_header("Depolama ve Veritabanı", f"{len(health.tables)} tablo")
        st.code(
            f"Veritabanı : {cfg.database_path}\n"
            f"Yüklemeler : {cfg.uploads_dir}\n"
            f"Raporlar   : {cfg.reports_dir}\n"
            f"Loglar     : {cfg.logs_dir}",
            language="text",
        )
        st.caption(f"Aktif tablolar: {', '.join(health.tables) if health.tables else 'Yok'}")

    with st.container(border=True):
        render_card_header("Python Bağımlılık Durumu", "Gerçek ortam taraması")
        dep_df = pd.DataFrame(
            [
                {
                    "Paket": d.display_name,
                    "Modül": d.import_name,
                    "Durum": "Kurulu" if d.installed else "Eksik",
                }
                for d in health.dependencies
            ]
        )
        st.dataframe(dep_df, width="stretch", hide_index=True, height=422)
