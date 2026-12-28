"""Ana Dashboard ('Genel Bakış') sayfası — tamamen gerçek SQLite verileri."""

from __future__ import annotations

import html

import streamlit as st

from src.services.container import ApplicationContainer
from src.ui.demo import render_demo_button
from src.services.health_service import SystemHealthReport
from src.ui.charts import (
    build_doc_type_distribution_figure,
    build_risk_distribution_figure,
)
from src.ui.components import (
    KpiCardData,
    render_card_header,
    render_empty_state,
    render_hero_header,
    render_html,
    render_kpi_grid,
)
from src.ui.constants import format_file_size


_STATUS_TR = {"tamamlandi": "Tamamlandı", "bekliyor": "Bekliyor", "calisiyor": "Çalışıyor", "hata": "Hata"}


def _format_short_date(iso_str: str) -> str:
    return iso_str.replace("T", " ")[:16]


def render_dashboard_page(container: ApplicationContainer, health: SystemHealthReport) -> None:
    """Genel Bakış sayfasını gerçek veritabanı ve sistem sağlığı verileriyle çizer."""
    snapshot = container.dashboard_service.get_snapshot(recent_limit=6)

    render_hero_header(
        db_ok=health.database_ok,
        ai_configured=health.ai_configured,
        ai_provider=health.ai_provider,
        version=health.app_version,
    )
    render_demo_button(container)

    kpi_cards = [
        KpiCardData(
            label="Toplam Belge",
            value=snapshot.total_documents,
            note="Kayıtlı belge sayısı",
            icon="▤",
            accent_color="#2563EB",
            icon_bg="#EFF6FF",
            icon_color="#1D4ED8",
        ),
        KpiCardData(
            label="Analiz Edilen Belge",
            value=snapshot.analyzed_documents,
            note=f"{snapshot.total_analyses} toplam analiz oturumu",
            icon="✓",
            accent_color="#0EA5E9",
            icon_bg="#F0F9FF",
            icon_color="#0284C7",
        ),
        KpiCardData(
            label="Tespit Edilen Tutarsızlık",
            value=snapshot.total_inconsistencies,
            note="Kural ve anlamsal çelişkiler",
            icon="△",
            accent_color="#F59E0B",
            icon_bg="#FFFBEB",
            icon_color="#B45309",
        ),
        KpiCardData(
            label="Kritik Risk",
            value=snapshot.critical_risks,
            note="Öncelikli müdahale gerektiren",
            icon="!",
            accent_color="#DC2626",
            icon_bg="#FEF2F2",
            icon_color="#B91C1C",
        ),
        KpiCardData(
            label="Oluşturulan Rapor",
            value=snapshot.total_reports,
            note="Kayıtlı PDF analiz raporları",
            icon="▧",
            accent_color="#10B981",
            icon_bg="#ECFDF5",
            icon_color="#047857",
        ),
    ]
    render_kpi_grid(kpi_cards)

    # Orta satır: Risk Dağılım Grafiği + Belge Türü Dağılımı (eşit yükseklik)
    chart_col_left, chart_col_right = st.columns([1.2, 1.0], gap="medium")

    with chart_col_left:
        with st.container(border=True, height="stretch"):
            render_card_header("Risk Dağılım Grafiği", "Düşük / Orta / Yüksek / Kritik")
            if snapshot.has_risk_data:
                fig = build_risk_distribution_figure(snapshot.risk_distribution)
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            else:
                render_empty_state(
                    "Henüz risk bulgusu bulunmuyor",
                    "Tutarsızlık Tespiti sayfasından kural tabanlı veya anlamsal analiz "
                    "çalıştırıldığında gerçek bulgu dağılımı bu grafikte görüntülenecektir.",
                    icon="◈",
                )

    with chart_col_right:
        with st.container(border=True, height="stretch"):
            render_card_header("Belge Türü Dağılımı", "Türlere göre")
            if snapshot.has_doc_type_data:
                fig_doc = build_doc_type_distribution_figure(snapshot.doc_type_distribution)
                st.plotly_chart(fig_doc, width="stretch", config={"displayModeBar": False})
            else:
                render_empty_state(
                    "Arşivde henüz belge yok",
                    "Belge Yükleme sayfasından PDF, DOCX veya XLSX belgeleri yüklediğinizde "
                    "sözleşme, fatura, ödeme planı gibi tür dağılımları burada listelenir.",
                    icon="▤",
                )

    # Alt satır: Son Analizler + Son Yüklenen Belgeler + Sistem Durumu (eşit yükseklik)
    bottom_left, bottom_mid, bottom_right = st.columns([1.1, 1.1, 1.05], gap="medium")

    with bottom_left:
        with st.container(border=True, height="stretch"):
            render_card_header("Son Analizler", f"Toplam {snapshot.total_analyses}")
            if snapshot.recent_analyses:
                rows_html = []
                for run in snapshot.recent_analyses:
                    badge_cls = "md-badge-green" if run.status == "tamamlandi" else "md-badge-blue"
                    rows_html.append(
                        f'<div class="md-list-row">'
                        f'<div class="md-list-main">'
                        f'<div class="md-list-title">{html.escape(run.title)}</div>'
                        f'<div class="md-list-meta">{run.document_count} belge · '
                        f'{run.finding_count} bulgu · {html.escape(_format_short_date(run.created_at))}</div>'
                        f'</div>'
                        f'<span class="md-badge {badge_cls}">{html.escape(_STATUS_TR.get(run.status, run.status))}</span>'
                        f'</div>'
                    )
                render_html("".join(rows_html))
            else:
                render_empty_state(
                    "Henüz analiz oturumu yok",
                    "Tutarsızlık Tespiti veya Risk Analizi sayfasından analiz başlatın.",
                    icon="⫠",
                )

    with bottom_mid:
        with st.container(border=True, height="stretch"):
            render_card_header("Son Yüklenen Belgeler", f"Toplam {snapshot.total_documents}")
            if snapshot.recent_documents:
                doc_rows = []
                for doc in snapshot.recent_documents:
                    doc_rows.append(
                        f'<div class="md-list-row">'
                        f'<div class="md-list-main">'
                        f'<div class="md-list-title">{html.escape(doc.original_filename)}</div>'
                        f'<div class="md-list-meta">{html.escape(doc.doc_type_label)} · '
                        f'{format_file_size(doc.size_bytes)} · v{doc.version_number}</div>'
                        f'</div>'
                        f'<span class="md-badge md-badge-slate">{html.escape(doc.file_format)}</span>'
                        f'</div>'
                    )
                render_html("".join(doc_rows))
            else:
                render_empty_state(
                    "Henüz kayıtlı belge yok",
                    "Belge Yükleme sayfasından belge kaydedebilirsiniz.",
                    icon="↑",
                )

    with bottom_right:
        with st.container(border=True, height="stretch"):
            render_card_header("Sistem Durumu", "Canlı")
            installed_count = sum(1 for d in health.dependencies if d.installed)
            total_deps = len(health.dependencies)
            status_rows = [
                ("Genel Durum", "Sağlıklı" if health.is_healthy else "Kontrol Gerekli", health.is_healthy),
                ("Veritabanı", "Hazır" if health.database_ok else "Hata", health.database_ok),
                ("Depolama Dizinleri", "Hazır" if health.directories_ok else "Eksik", health.directories_ok),
                ("AI Sağlayıcı", health.ai_provider.upper() if health.ai_configured else "Çevrimdışı", health.ai_configured),
                ("OCR Motoru", "Etkin" if health.ocr_enabled else "Devre Dışı", health.ocr_enabled),
                ("Bağımlılıklar", f"{installed_count}/{total_deps} kurulu", installed_count == total_deps),
            ]
            html_rows = []
            for label, val, ok in status_rows:
                tone = "md-badge-green" if ok else "md-badge-slate"
                if label == "Genel Durum" and not ok:
                    tone = "md-badge-red"
                html_rows.append(
                    f'<div class="md-status-row">'
                    f'<span class="md-status-key">{html.escape(label)}</span>'
                    f'<span class="md-badge {tone}">{html.escape(val)}</span>'
                    f'</div>'
                )
            render_html("".join(html_rows))
