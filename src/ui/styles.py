"""MULTIDOC AI için kurumsal, modern ve sade özel CSS tasarım sistemi."""

from __future__ import annotations

import streamlit as st

CUSTOM_CSS = """
<style>
  /* ---------- Temel Tipografi ve Çalışma Alanı ---------- */
  :root {
    --md-navy: #0B1220;
    --md-navy-soft: #131E33;
    --md-blue: #2563EB;
    --md-blue-hover: #1D4ED8;
    --md-cyan: #0EA5E9;
    --md-bg: #F4F6FA;
    --md-surface: #FFFFFF;
    --md-border: #E2E8F0;
    --md-border-strong: #CBD5E1;
    --md-text: #0F172A;
    --md-muted: #475569;
    --md-subtle: #64748B;
    --md-success: #059669;
    --md-warning: #D97706;
    --md-danger: #DC2626;
    --md-critical: #991B1B;
  }

  .stApp {
    background-color: var(--md-bg);
    color: var(--md-text);
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  }

  /* Streamlit varsayılan üst boşluk/chrome sadeleştirmesi */
  header[data-testid="stHeader"] {
    background: transparent;
    border-bottom: none;
    height: 2.2rem !important;
    min-height: 2.2rem !important;
  }
  #MainMenu, footer {
    visibility: hidden;
  }
  .block-container,
  div[data-testid="stMainBlockContainer"] {
    padding-top: 0.9rem !important;
    padding-bottom: 1.6rem !important;
    padding-left: 1.85rem !important;
    padding-right: 1.85rem !important;
    max-width: 1480px;
  }
  div[data-testid="stMainBlockContainer"] > div[data-testid="stVerticalBlock"],
  div[data-testid="stMainBlockContainer"] > div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"] {
    gap: 0.95rem !important;
  }
  div[data-testid="stMarkdownContainer"] > p:empty {
    display: none;
  }
  /* Streamlit'in özel HTML başlıklarına eklediği gizli çapa ikonlarını ve dev boşlukları kapat */
  .md-hero [data-testid="stHeaderActionElements"],
  .md-page-header [data-testid="stHeaderActionElements"],
  .md-card-header [data-testid="stHeaderActionElements"],
  .md-hero a.header-anchor,
  .md-page-header a.header-anchor,
  .md-card-header a.header-anchor {
    display: none !important;
  }
  /* Kart içi hizalama ve gereksiz alt boşlukların giderilmesi (Streamlit 1.4x–1.6x uyumlu) */
  div[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--md-surface);
    border-color: var(--md-border) !important;
    border-radius: 14px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }
  div[data-testid="stVerticalBlockBorderWrapper"] > div {
    padding: 0.95rem 1.15rem 1.15rem 1.15rem !important;
  }
  /* Streamlit 1.6x st.container(border=True) için güvenli kenarlıklı kart boşluğu */
  div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"] {
    box-sizing: border-box;
  }
  div[data-testid="stHorizontalBlock"] {
    align-items: stretch !important;
    gap: 0.95rem !important;
  }
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlockBorderWrapper"],
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {
    height: 100%;
  }

  /* ---------- Sol Navigasyon Menüsü (Koyu Kurumsal Tema) ---------- */
  section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0B1220 0%, #101A2E 60%, #0F172A 100%) !important;
    border-right: 1px solid rgba(148, 163, 184, 0.14);
    min-width: 268px !important;
    max-width: 268px !important;
  }
  section[data-testid="stSidebar"] > div:first-child {
    padding-top: 0.65rem;
    padding-left: 0.85rem;
    padding-right: 0.85rem;
    padding-bottom: 0.75rem;
  }
  section[data-testid="stSidebar"] .stMarkdown p,
  section[data-testid="stSidebar"] .stMarkdown span,
  section[data-testid="stSidebar"] label {
    color: #CBD5E1;
  }

  .md-sidebar-brand {
    display: flex;
    align-items: center;
    gap: 0.68rem;
    padding: 0.2rem 0.4rem 0.72rem 0.4rem;
    margin-bottom: 0.45rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  }
  .md-sidebar-brand-title {
    color: #FFFFFF;
    font-size: 1.05rem;
    font-weight: 750;
    letter-spacing: 0.04em;
    line-height: 1.15;
  }
  .md-sidebar-brand-sub {
    color: #94A3B8;
    font-size: 0.66rem;
    font-weight: 500;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    margin-top: 0.14rem;
  }

  .md-nav-group {
    color: #64748B;
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin: 0.36rem 0 0.14rem 0.5rem;
  }

  /* Sidebar navigasyon butonları */
  section[data-testid="stSidebar"] div.stButton > button {
    width: 100%;
    justify-content: flex-start !important;
    text-align: left !important;
    border-radius: 9px !important;
    padding: 0.36rem 0.72rem !important;
    margin-bottom: 0.08rem !important;
    font-size: 0.855rem !important;
    font-weight: 500 !important;
    border: 1px solid transparent !important;
    transition: all 0.16s ease !important;
    box-shadow: none !important;
    background: transparent !important;
    color: #CBD5E1 !important;
  }
  section[data-testid="stSidebar"] div.stButton > button p {
    margin: 0 !important;
    color: inherit !important;
    font-size: 0.855rem !important;
    line-height: 1.2 !important;
    white-space: nowrap;
  }
  section[data-testid="stSidebar"] div.stButton > button:hover {
    background: rgba(59, 130, 246, 0.12) !important;
    color: #FFFFFF !important;
    border-color: rgba(59, 130, 246, 0.25) !important;
  }
  section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, rgba(37, 99, 235, 0.96) 0%, rgba(29, 78, 216, 0.88) 100%) !important;
    color: #FFFFFF !important;
    border-color: rgba(96, 165, 250, 0.45) !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.28) !important;
    font-weight: 600 !important;
  }

  .md-sidebar-footer {
    margin-top: 0.52rem;
    padding: 0.58rem 0.78rem;
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(148, 163, 184, 0.14);
  }
  .md-sidebar-footer-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.73rem;
    color: #94A3B8;
    margin-bottom: 0.26rem;
  }
  .md-sidebar-footer-row:last-child {
    margin-bottom: 0;
  }
  .md-dot-ok {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #10B981;
    margin-right: 0.38rem;
  }
  .md-dot-warn {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #F59E0B;
    margin-right: 0.38rem;
  }
  .md-dot-err {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #EF4444;
    margin-right: 0.38rem;
  }

  /* ---------- Üst Başlık Bandı (Hero Header) ---------- */
  .md-hero {
    background: linear-gradient(125deg, #0B1220 0%, #14223D 62%, #1E3A5F 100%);
    border-radius: 16px;
    padding: 1.05rem 1.45rem;
    margin: 0 0 0.25rem 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.2rem;
    border: 1px solid rgba(148, 163, 184, 0.18);
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.08);
  }
  .md-hero-left {
    display: flex;
    align-items: center;
    gap: 0.95rem;
  }
  .md-hero-logo-box {
    width: 50px;
    height: 50px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 13px;
    flex-shrink: 0;
  }
  .md-hero-kicker {
    color: #93C5FD !important;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    margin: 0 0 0.2rem 0;
    line-height: 1.2;
  }
  div[data-testid="stMarkdownContainer"] h1.md-hero-title,
  .md-hero h1.md-hero-title,
  h1.md-hero-title {
    color: #FFFFFF !important;
    font-size: 1.55rem !important;
    font-weight: 750 !important;
    letter-spacing: -0.015em !important;
    line-height: 1.18 !important;
    margin: 0 !important;
    padding: 0 !important;
  }
  div[data-testid="stMarkdownContainer"] p.md-hero-subtitle,
  .md-hero p.md-hero-subtitle,
  p.md-hero-subtitle {
    color: #CBD5E1 !important;
    font-size: 0.86rem !important;
    margin: 0.22rem 0 0 0 !important;
    padding: 0 !important;
    line-height: 1.35 !important;
  }
  .md-hero-badges {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 0.45rem;
  }
  .md-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    padding: 0.32rem 0.72rem;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 600;
    white-space: nowrap;
  }
  .md-pill-dark-blue {
    background: rgba(59, 130, 246, 0.22);
    color: #DBEAFE;
    border: 1px solid rgba(96, 165, 250, 0.35);
  }
  .md-pill-dark-green {
    background: rgba(16, 185, 129, 0.18);
    color: #D1FAE5;
    border: 1px solid rgba(52, 211, 153, 0.35);
  }
  .md-pill-dark-amber {
    background: rgba(245, 158, 11, 0.18);
    color: #FEF3C7;
    border: 1px solid rgba(251, 191, 36, 0.35);
  }

  /* ---------- Sayfa İçi Başlık ---------- */
  .md-page-header {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 1rem;
    padding-bottom: 0.85rem;
    margin-bottom: 0.6rem;
    border-bottom: 1px solid var(--md-border);
  }
  div[data-testid="stMarkdownContainer"] h2.md-page-title,
  .md-page-header h2.md-page-title,
  h2.md-page-title {
    color: var(--md-text) !important;
    font-size: 1.42rem !important;
    font-weight: 750 !important;
    letter-spacing: -0.015em !important;
    line-height: 1.2 !important;
    margin: 0 !important;
    padding: 0 !important;
  }
  div[data-testid="stMarkdownContainer"] p.md-page-desc,
  .md-page-header p.md-page-desc,
  p.md-page-desc {
    color: var(--md-muted) !important;
    font-size: 0.88rem !important;
    line-height: 1.4 !important;
    margin: 0.24rem 0 0 0 !important;
    padding: 0 !important;
  }

  /* ---------- KPI İstatistik Kartları ---------- */
  .md-kpi-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.9rem;
    margin: 0.1rem 0 0.25rem 0;
    align-items: stretch;
  }
  .md-kpi-card {
    background: var(--md-surface);
    border: 1px solid var(--md-border);
    border-radius: 13px;
    padding: 0.95rem 1.05rem 1.0rem 1.05rem;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 126px;
    height: 100%;
    box-sizing: border-box;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
  }
  .md-kpi-card:hover {
    transform: translateY(-1px);
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06);
    border-color: var(--md-border-strong);
  }
  .md-kpi-accent {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
  }
  .md-kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.45rem;
    margin-bottom: 0.5rem;
  }
  .md-kpi-label {
    color: var(--md-muted);
    font-size: 0.77rem;
    font-weight: 600;
    line-height: 1.28;
  }
  .md-kpi-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.88rem;
    font-weight: 700;
    flex-shrink: 0;
  }
  .md-kpi-body {
    margin-top: auto;
  }
  .md-kpi-value {
    color: var(--md-text);
    font-size: 1.9rem;
    font-weight: 750;
    line-height: 1.08;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
  }
  .md-kpi-note {
    color: var(--md-subtle);
    font-size: 0.72rem;
    line-height: 1.3;
    margin-top: 0.34rem;
  }

  /* ---------- Yüzey Kartları (Panel) ---------- */
  .md-card {
    background: var(--md-surface);
    border: 1px solid var(--md-border);
    border-radius: 14px;
    padding: 1.18rem 1.3rem;
    margin-bottom: 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }
  .md-card-header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.35rem 0.65rem;
    margin: 0 0 0.7rem 0;
    padding: 0 0 0.55rem 0;
    border-bottom: 1px solid #F1F5F9;
  }
  div[data-testid="stMarkdownContainer"] h3.md-card-title,
  .md-card-header h3.md-card-title,
  h3.md-card-title {
    color: var(--md-text) !important;
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    line-height: 1.25 !important;
    margin: 0 !important;
    padding: 0 !important;
    white-space: nowrap;
  }
  .md-card-subtitle {
    color: var(--md-subtle) !important;
    font-size: 0.75rem !important;
    font-weight: 500 !important;
    line-height: 1.25 !important;
    white-space: normal;
  }

  /* ---------- Rozetler ---------- */
  .md-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 600;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .md-badge-blue { background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; }
  .md-badge-green { background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; }
  .md-badge-amber { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
  .md-badge-red { background: #FEF2F2; color: #B91C1C; border: 1px solid #FECACA; }
  .md-badge-slate { background: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }

  /* ---------- Boş Durum (Empty State) ---------- */
  .md-empty {
    text-align: center;
    padding: 1.55rem 1.2rem;
    min-height: 222px;
    margin: 0.1rem 0 0.15rem 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    border: 1px dashed var(--md-border-strong);
    border-radius: 11px;
    background: #F8FAFC;
    box-sizing: border-box;
  }
  .md-empty-icon {
    font-size: 1.55rem;
    color: #94A3B8;
    margin-bottom: 0.45rem;
  }
  .md-empty-title {
    color: #334155;
    font-size: 0.91rem;
    font-weight: 650;
    margin-bottom: 0.22rem;
  }
  .md-empty-text {
    color: #64748B;
    font-size: 0.8rem;
    max-width: 420px;
    margin: 0 auto;
    line-height: 1.45;
  }

  /* ---------- Sistem Durumu Satırları ---------- */
  .md-status-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.55rem;
    padding: 0.54rem 0;
    border-bottom: 1px solid #F1F5F9;
    font-size: 0.83rem;
  }
  .md-status-row:last-child {
    border-bottom: none;
    padding-bottom: 0.25rem;
  }
  .md-status-key {
    color: var(--md-muted);
    font-weight: 500;
    min-width: 0;
    line-height: 1.28;
  }
  .md-status-val {
    color: var(--md-text);
    font-weight: 600;
    text-align: right;
  }

  /* ---------- Dosya Yükleme Alanı & Tablo Araç Çubuğu ---------- */
  div[data-testid="stDataFrame"] {
    margin-top: 0.35rem;
  }
  div[data-testid="stDataFrame"] div[data-testid="stElementToolbar"] {
    top: 0.25rem !important;
    right: 0.25rem !important;
  }
  div[data-testid="stFileUploader"] {
    margin-bottom: 0.35rem;
  }
  section[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF !important;
    border: 2px dashed #93C5FD !important;
    border-radius: 14px !important;
    padding: 1.8rem 1.5rem !important;
    transition: border-color 0.16s ease, background 0.16s ease;
  }
  section[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #2563EB !important;
    background: #F8FBFF !important;
  }

  /* ---------- Bilgi Şeridi ---------- */
  .md-notice {
    display: flex;
    align-items: flex-start;
    gap: 0.72rem;
    padding: 0.88rem 1.05rem;
    border-radius: 11px;
    margin-bottom: 1rem;
    font-size: 0.84rem;
    line-height: 1.48;
  }
  .md-notice-info {
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    color: #1E3A8A;
  }
  .md-notice-amber {
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    color: #78350F;
  }

  /* ---------- Liste Satırları (Son Belgeler / Son Analizler) ---------- */
  .md-list-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.8rem;
    padding: 0.65rem 0.2rem;
    border-bottom: 1px solid #F1F5F9;
  }
  .md-list-row:last-child {
    border-bottom: none;
  }
  .md-list-main {
    min-width: 0;
  }
  .md-list-title {
    color: #0F172A;
    font-size: 0.86rem;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .md-list-meta {
    color: #64748B;
    font-size: 0.75rem;
    margin-top: 0.14rem;
  }

  /* ---------- Modül Yol Haritası Kartı ---------- */
  .md-cap-item {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
    padding: 0.56rem 0.7rem;
    border-radius: 9px;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    margin-bottom: 0.5rem;
    font-size: 0.84rem;
    color: #1E293B;
  }
  .md-cap-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #3B82F6;
    margin-top: 0.42rem;
    flex-shrink: 0;
  }

  /* ---------- Duyarlılık ---------- */
  @media (max-width: 1220px) {
    .md-kpi-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  @media (max-width: 880px) {
    div[data-testid="stHorizontalBlock"] {
      flex-wrap: wrap !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
      min-width: 280px !important;
    }
  }
  @media (max-width: 820px) {
    .md-kpi-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .md-hero {
      flex-direction: column;
      align-items: flex-start;
    }
    .md-hero-badges {
      justify-content: flex-start;
    }
  }
  @media (max-width: 520px) {
    .md-kpi-grid {
      grid-template-columns: 1fr;
    }
  }
  /* Lavanta gri: sayfa arka planı ve kartlar (başlık ve menü değişmez) */
  :root { --md-bg: #ECEDF8 !important; --md-surface: #F8F8FE !important; }
  .stApp { background-color: #ECEDF8 !important; }
  .stApp [data-testid="stMetric"],
  .stApp [data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"] { background: #F8F8FE !important; }
</style>
"""


DARK_CSS = """
<style>
  :root {
    --md-bg: #0F1522 !important; --md-surface: #172033 !important; --md-border: #2A3650 !important;
    --md-border-strong: #3B4A6B !important; --md-text: #E5E9F5 !important; --md-muted: #B6C0D6 !important;
    --md-subtle: #97A3BD !important;
  }
  .stApp { background-color: #0F1522 !important; color: #E5E9F5 !important; }
  .stApp [data-testid="stMain"] :is(h1,h2,h3,h4,p,label,li,summary,[data-testid="stText"]) { color: #E5E9F5 !important; }
  .stApp [data-testid="stCaptionContainer"] p { color: #97A3BD !important; }
  .stApp [data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"],
  .stApp [data-testid="stMetric"], .md-kpi-card, .md-card, .md-empty, .md-list-row, .md-cap-item, .md-doc {
    background: #172033 !important; border-color: #2A3650 !important; color: #E5E9F5 !important;
  }
  .stApp :is(.md-page-header h1,.md-card-header h3,.md-kpi-value,.md-list-title,.md-status-val,.md-empty-title) { color: #F1F4FC !important; }
  .stApp :is(.md-kpi-label,.md-kpi-note,.md-card-subtitle,.md-list-meta,.md-status-key,.md-empty-text,.md-page-header p) { color: #97A3BD !important; }
  .md-notice { background: #1C2942 !important; color: #E5E9F5 !important; border-color: #3B4A6B !important; }
  /* Giriş alanları, açılır listeler, düğmeler ve dosya kutusu */
  .stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"], .stApp [data-baseweb="base-input"],
  .stApp input, .stApp textarea, [data-testid="stFileUploaderDropzone"],
  .stApp [data-testid="stMain"] button:not([kind="primary"]):not([data-baseweb="tab"]) {
    background-color: #1C2942 !important; color: #E5E9F5 !important; border-color: #3B4A6B !important;
  }
  [data-baseweb="popover"] ul, [data-baseweb="popover"] li { background-color: #1C2942 !important; color: #E5E9F5 !important; }
  [data-testid="stFileUploaderDropzone"] * { color: #E5E9F5 !important; }
  .stApp [data-testid="stMain"] [data-testid="stFileUploader"] section,
  .stApp [data-testid="stMain"] [data-testid="stFileUploaderDropzone"] { background: #1C2942 !important; border-color: #3B4A6B !important; }
  .stApp [data-testid="stFileUploader"] section :is(span,small,div) { color: #E5E9F5 !important; }
  .stApp [data-testid="stSelectbox"] div, .stApp [data-testid="stMultiSelect"] div:not([data-baseweb="tag"]) { background-color: #1C2942 !important; border-color: #3B4A6B !important; }
  .stApp [data-baseweb="tag"], .stApp [data-testid="stMultiSelect"] [data-baseweb="tag"] * { background-color: #2563EB !important; color: #FFFFFF !important; }
  .stApp :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) :is(div,span,input) { color: #E5E9F5 !important; }
  .stApp input::placeholder { color: #97A3BD !important; }
  .js-plotly-plot .bg-arc path { fill: #26324D !important; }
  .stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stWidgetLabel"] * { background: transparent !important; }
  /* Tablo tuval üzerine çizildiği için renkleri ters çevrilir */
  [data-testid="stDataFrame"] { filter: invert(0.9) hue-rotate(180deg); }
  .js-plotly-plot text { fill: #CBD5E1 !important; }
  .js-plotly-plot :is(.gridlayer path, .zerolinelayer path) { stroke: #2A3650 !important; }
  .stApp .md-card-header { border-color: #2A3650 !important; }
  .stApp .md-status-row { border-color: #2A3650 !important; }
  [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { color: #CBD5E1 !important; }
  [data-testid="stImage"] img { border-radius: 8px; }
</style>
"""


def inject_global_styles() -> None:
    """Özel kurumsal CSS tasarım sistemini boş satır ve girintisiz olarak uygular."""
    compact_css = " ".join(line.strip() for line in CUSTOM_CSS.splitlines() if line.strip())
    st.markdown(compact_css, unsafe_allow_html=True)
    if st.session_state.get("dark_mode"):
        st.markdown(DARK_CSS, unsafe_allow_html=True)
