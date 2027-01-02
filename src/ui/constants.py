"""MULTIDOC AI arayüz sabitleri, marka SVG logosu ve modül durum tanımları."""

from __future__ import annotations

from dataclasses import dataclass

APP_BRAND_NAME = "MULTIDOC AI"
APP_SUBTITLE = "Akıllı Çoklu Belge Doğrulama, Analiz ve Tutarsızlık Tespit Sistemi"
APP_PHASE_BADGE = "Belge Doğrulama ve Analiz"

# Temiz, ölçeklenebilir geometrik marka logosu (inline SVG)
LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40" fill="none">
  <defs>
    <linearGradient id="md_grad" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#2563EB"/>
      <stop offset="100%" stop-color="#0EA5E9"/>
    </linearGradient>
  </defs>
  <rect width="40" height="40" rx="10" fill="url(#md_grad)"/>
  <rect x="9" y="8" width="15" height="19" rx="2.5" fill="#FFFFFF" fill-opacity="0.28"/>
  <rect x="13" y="12" width="18" height="20" rx="2.5" fill="#FFFFFF"/>
  <line x1="17" y1="18" x2="27" y2="18" stroke="#1E3A8A" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="17" y1="22" x2="24" y2="22" stroke="#64748B" stroke-width="1.6" stroke-linecap="round"/>
  <circle cx="26.5" cy="27" r="4.5" fill="#10B981" stroke="#FFFFFF" stroke-width="1.5"/>
  <path d="M24.8 27L26 28.2L28.4 25.8" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


@dataclass(frozen=True)
class NavItem:
    """Sol navigasyon menüsü öğesi."""

    key: str
    label: str
    icon: str
    group: str
    phase_status: str  # "active" | "partial" | "planned"
    phase_label: str


NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem("dashboard", "Genel Bakış", "▣", "ÇALIŞMA ALANI", "active", "Aktif"),
    NavItem("upload", "Belge Yükleme", "↑", "ÇALIŞMA ALANI", "active", "Aktif"),
    NavItem("archive", "Belge Arşivi", "▤", "ÇALIŞMA ALANI", "active", "Aktif"),
    NavItem("multi_analysis", "Çoklu Belge Analizi", "⫠", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("inconsistency", "Tutarsızlık Tespiti", "△", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("risk", "Risk Analizi", "◈", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("legal", "Hukuki İnceleme", "§", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("assistant", "Hukuki Sohbet", "✦", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("writing", "Yazışma Hazırlama", "✎", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("graph", "Bilgi Ağı", "◎", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("version_diff", "Sürüm Karşılaştırma", "⇄", "ANALİZ MOTORLARI", "active", "Aktif"),
    NavItem("reports", "Analiz Raporları", "▧", "ÇIKTI & YÖNETİM", "active", "Aktif"),
    NavItem("settings", "Ayarlar", "⚙", "ÇIKTI & YÖNETİM", "active", "Aktif"),
)

NAV_MAP: dict[str, NavItem] = {item.key: item for item in NAV_ITEMS}


@dataclass(frozen=True)
class PlannedModuleSpec:
    """Henüz geliştirilmemiş modüller için dürüst kapsam ve yol haritası tanımı."""

    key: str
    title: str
    target_phase: str
    summary: str
    capabilities: tuple[str, ...]
    dependencies: tuple[str, ...]
    metric_label: str


PLANNED_MODULES: dict[str, PlannedModuleSpec] = {}


def format_file_size(size_bytes: int) -> str:
    """Bayt cinsinden dosya boyutunu okunabilir biçime dönüştürür."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"
