"""Resmî Türk mevzuat kaynaklarının kontrollü envanteri.

Bu katalog, kaynağın varlığını ve kapsamını tanımlar; kendiliğinden mevzuat
metni indirmez. Tam metin aktarımı ayrı bir doğrulama/izin aşamasında yapılır.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OfficialSource:
    source_id: str
    name: str
    url: str
    source_type: str
    update_frequency: str
    scope: str


OFFICIAL_SOURCES: tuple[OfficialSource, ...] = (
    OfficialSource(
        source_id="mevzuat_about",
        name="Mevzuat Bilgi Sistemi – Hakkımızda ve kapsam",
        url="https://www.mevzuat.gov.tr/hakkimizda",
        source_type="official_catalog",
        update_frequency="daily_claimed_by_source",
        scope=(
            "Anayasa, kanunlar, KHK'ler, Cumhurbaşkanlığı kararnameleri, tüzükler, "
            "kararlar, genelgeler, yönetmelikler ve 01.01.2004 sonrası tebliğler "
            "hakkındaki resmî kapsam ve sayısal bilgiler."
        ),
    ),
    OfficialSource(
        source_id="mevzuat_help",
        name="Mevzuat Bilgi Sistemi – Kullanıcı rehberi",
        url="https://www.mevzuat.gov.tr/Yardim",
        source_type="official_search_guide",
        update_frequency="on_change",
        scope="Mevzuat Bilgi Sistemi arama alanları ve kullanım açıklamaları.",
    ),
    OfficialSource(
        source_id="resmigazete_home",
        name="T.C. Resmî Gazete – Güncel sayı",
        url="https://www.resmigazete.gov.tr/",
        source_type="official_publication",
        update_frequency="publication_days",
        scope="Günlük Resmî Gazete sayısı, yayımlanan düzenlemelerin başlıkları ve bağlantıları.",
    ),
    OfficialSource(
        source_id="resmigazete_archive",
        name="T.C. Resmî Gazete – Arşiv",
        url="https://www.resmigazete.gov.tr/arsiv",
        source_type="official_archive",
        update_frequency="publication_days",
        scope="07.02.1921 tarihinden itibaren Resmî Gazete sayılarına erişim.",
    ),
)


MEVZUAT_TYPES: tuple[str, ...] = (
    "Anayasa",
    "Kanun",
    "Kanun Hükmünde Kararname",
    "Cumhurbaşkanlığı Kararnamesi",
    "Tüzük",
    "Cumhurbaşkanı Kararı",
    "Cumhurbaşkanlığı Genelgesi",
    "Cumhurbaşkanlığı Yönetmeliği",
    "Bakanlar Kurulu Yönetmeliği",
    "Kurum, Kuruluş ve Üniversite Yönetmeliği",
    "Tebliğ (Mevzuat Bilgi Sistemi kapsamı: 01.01.2004 sonrası)",
    "Diğer Resmî Gazete düzenlemeleri ve ilanları",
)


def source_catalog_as_dicts() -> list[dict[str, str]]:
    return [
        {
            "source_id": source.source_id,
            "name": source.name,
            "url": source.url,
            "source_type": source.source_type,
            "update_frequency": source.update_frequency,
            "scope": source.scope,
        }
        for source in OFFICIAL_SOURCES
    ]
