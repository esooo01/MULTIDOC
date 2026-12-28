"""Yeniden kullanılabilir kurumsal Streamlit UI bileşenleri."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

import streamlit as st

from datetime import datetime

from src.ui.constants import APP_BRAND_NAME, APP_PHASE_BADGE, APP_SUBTITLE, LOGO_SVG

_TAG_GAP_RE = re.compile(r">\s+<")


def compact_html(markup: str) -> str:
    """CommonMark'ın girintili HTML satırlarını kod bloğu sanmasını önler.

    Streamlit `st.markdown(..., unsafe_allow_html=True)` içinde 4+ boşluk girinti
    veya boş satırlar HTML bloğunu bozarak ham `<div ...>` kodlarını ekrana basabilir.
    Bu yardımcı tüm satır başı girintilerini ve boş satırları temizler.
    """
    lines = [line.strip() for line in markup.splitlines() if line.strip()]
    joined = " ".join(lines)
    return _TAG_GAP_RE.sub("><", joined)


def render_html(markup: str) -> None:
    """Güvenli ve CommonMark-uyumlu HTML çıktısı basar."""
    st.markdown(compact_html(markup), unsafe_allow_html=True)


@dataclass(frozen=True)
class KpiCardData:
    """KPI istatistik kartı verisi."""

    label: str
    value: int | str
    note: str
    icon: str
    accent_color: str
    icon_bg: str
    icon_color: str


def build_kpi_grid_html(cards: list[KpiCardData]) -> str:
    """5 kolonlu duyarlı KPI kartları için tek satırlı, girintisiz HTML üretir."""
    items_html: list[str] = []
    for card in cards:
        items_html.append(
            f'<div class="md-kpi-card">'
            f'<div class="md-kpi-accent" style="background:{html.escape(card.accent_color)};"></div>'
            f'<div class="md-kpi-top">'
            f'<span class="md-kpi-label">{html.escape(card.label)}</span>'
            f'<span class="md-kpi-icon" style="background:{html.escape(card.icon_bg)};'
            f'color:{html.escape(card.icon_color)};">{html.escape(card.icon)}</span>'
            f'</div>'
            f'<div class="md-kpi-body">'
            f'<div class="md-kpi-value">{html.escape(str(card.value))}</div>'
            f'<div class="md-kpi-note">{html.escape(card.note)}</div>'
            f'</div>'
            f'</div>'
        )
    return compact_html(f'<div class="md-kpi-grid">{"".join(items_html)}</div>')


def short_version(version: str) -> str:
    return version.split("-")[0]


def render_hero_header(
    *,
    db_ok: bool,
    ai_configured: bool,
    ai_provider: str,
    version: str,
) -> None:
    """Ana dashboard üst bölümünde MULTIDOC AI logosu, başlığı ve canlı durum rozetlerini çizer."""
    db_pill = (
        '<span class="md-pill md-pill-dark-green"><span class="md-dot-ok"></span>Veritabanı Bağlı</span>'
        if db_ok
        else '<span class="md-pill md-pill-dark-amber"><span class="md-dot-err"></span>DB Bağlantı Hatası</span>'
    )
    ai_label = f"AI: {ai_provider.upper()}" if ai_configured else "AI: Çevrimdışı Mod"
    ai_cls = "md-pill-dark-green" if ai_configured else "md-pill-dark-amber"
    ai_dot = "md-dot-ok" if ai_configured else "md-dot-warn"

    markup = (
        f'<div class="md-hero">'
        f'<div class="md-hero-left">'
        f'<div class="md-hero-logo-box">{LOGO_SVG}</div>'
        f'<div>'
        f'<div class="md-hero-kicker">{html.escape(APP_PHASE_BADGE)} • v{html.escape(short_version(version))}</div>'
        f'<h1 class="md-hero-title">{html.escape(APP_BRAND_NAME)}</h1>'
        f'<p class="md-hero-subtitle">{html.escape(APP_SUBTITLE)}</p>'
        f'</div>'
        f'</div>'
        f'<div class="md-hero-badges">'
        f'{db_pill}'
        f'<span class="md-pill {ai_cls}"><span class="{ai_dot}"></span>{html.escape(ai_label)}</span>'
        f'<span class="md-pill md-pill-dark-blue">PDF · DOCX · XLSX</span>'
        f'</div>'
        f'</div>'
    )
    render_html(markup)


def render_page_header(title: str, description: str, badge_text: str = "", badge_tone: str = "blue") -> None:
    """Alt sayfalar için tutarlı başlık ve durum rozeti."""
    badge_html = (
        f'<span class="md-badge md-badge-{html.escape(badge_tone)}">{html.escape(badge_text)}</span>'
        if badge_text
        else ""
    )
    render_html(
        f'<div class="md-page-header">'
        f'<div>'
        f'<h2 class="md-page-title">{html.escape(title)}</h2>'
        f'<p class="md-page-desc">{html.escape(description)}</p>'
        f'</div>'
        f'<div>{badge_html}</div>'
        f'</div>'
    )


def render_kpi_grid(cards: list[KpiCardData]) -> None:
    """5 kolonlu duyarlı KPI istatistik kartı ızgarasını çizer."""
    render_html(build_kpi_grid_html(cards))


def render_card_header(title: str, subtitle: str = "") -> None:
    """Kart içi bölüm başlığı."""
    sub_html = f'<span class="md-card-subtitle">{html.escape(subtitle)}</span>' if subtitle else ""
    render_html(
        f'<div class="md-card-header">'
        f'<h3 class="md-card-title">{html.escape(title)}</h3>'
        f'{sub_html}'
        f'</div>'
    )


def render_empty_state(title: str, message: str, icon: str = "○") -> None:
    """Veri yokken sahte kayıt yerine temiz boş durum kutusu gösterir."""
    render_html(
        f'<div class="md-empty">'
        f'<div class="md-empty-icon">{html.escape(icon)}</div>'
        f'<div class="md-empty-title">{html.escape(title)}</div>'
        f'<div class="md-empty-text">{html.escape(message)}</div>'
        f'</div>'
    )


def render_notice(message: str, *, tone: str = "info", icon: str = "ℹ") -> None:
    """Sade kurumsal bilgi/uyarı şeridi."""
    css_cls = "md-notice-amber" if tone == "amber" else "md-notice-info"
    render_html(
        f'<div class="md-notice {css_cls}">'
        f'<span style="font-weight:700;font-size:0.95rem;">{html.escape(icon)}</span>'
        f'<div>{html.escape(message)}</div>'
        f'</div>'
    )


def document_label(record) -> str:
    """Listelerde dosya adını yükleme zamanıyla gösterir."""
    try:
        when = datetime.fromisoformat(record.created_at).astimezone().strftime("%d.%m.%Y %H:%M")
    except ValueError:
        when = record.created_at
    return f"{record.original_filename} · {when}"
