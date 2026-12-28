"""Hukuki İnceleme sayfası: ön tarama ve ilgili madde metni."""

from __future__ import annotations

from html import escape

import streamlit as st

from src.legal.checker import LAW_NAMES, MEVZUAT_DATE, article_text, scan
from src.services.container import ApplicationContainer
from src.ui.components import (
    document_label,
    render_card_header,
    render_empty_state,
    render_page_header,
)


# Başlığa göre, sözleşmede olması gerekenin sade anlatımı.
EXPECTED = {
    "Sınırsız sorumsuzluk kaydı":
        "Ağır kusur ve kast sorumsuzluk kaydının dışında tutulmalıdır.",
    "Yalnız işçiye yüklenen ceza koşulu olabilir":
        "Ceza koşulu yalnızca işçiye yüklenmemeli, işveren için de karşılığı olmalıdır.",
    "İki yılı aşan rekabet yasağı":
        "Rekabet yasağı, özel durum ve koşullar dışında en fazla 2 yıl olmalıdır.",
    "İki ayı aşan deneme süresi":
        "Deneme süresi en fazla 2 ay olmalıdır (toplu iş sözleşmesi varsa en fazla 4 ay).",
    "Tek taraflı değişiklik yetkisi":
        "Koşullar tüketici aleyhine tek taraflı olarak değiştirilememelidir.",
    "Cayma hakkını kaldıran ifade":
        "Kanunun tanıdığı cayma hakkı korunmalıdır (istisna olup olmadığı kontrol edilmeli).",
}


def _render_finding(place: str, finding, law: str) -> None:
    """Sözleşme cümlesini kırmızı, olması gerekeni ayrı ve kalın gösterir."""
    box = "border-radius:8px;padding:10px 14px;margin-top:6px;"
    st.markdown(
        f'<div style="margin-top:18px;font-weight:700">{escape(finding.title)}</div>'
        f'<div style="font-size:13px;color:#64748B">{escape(law)} m.{finding.article}'
        f" · Konum: {escape(place)}</div>"
        f'<div style="{box}background:#FEF2F2;border-left:5px solid #DC2626;color:#B91C1C">'
        f'<div style="font-size:12px">SÖZLEŞMENİZDE (incelenmeli)</div>'
        f"{escape(finding.sentence)}</div>"
        f'<div style="{box}background:#FFFFFF;border-left:5px solid #059669;color:#0F172A">'
        f'<div style="font-size:12px;color:#047857">OLMASI GEREKEN</div>'
        f"<b>{escape(EXPECTED.get(finding.title, finding.reason))}</b></div>",
        unsafe_allow_html=True,
    )


def document_findings(pages) -> list[tuple[str, object]]:
    """(konum, bulgu) listesi. Belge türü belge genelinden anlaşılır."""
    parts = []
    for page in pages:
        cells = [" ".join(row) + "." for table in page.tables for row in table.rows]
        parts.append((page.page_label or str(page.index + 1), "\n".join([page.text, *cells])))
    context = "\n".join(text for _, text in parts)
    return [(place, finding) for place, text in parts for finding in scan(text, context)]


def render_legal_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Hukuki İnceleme",
        description="Sözleşmede hukuken incelenmesi gereken ifadeleri bulur.",
        badge_text="Ön Tarama",
        badge_tone="amber",
    )
    st.warning(
        "Bu sayfa hukuki görüş vermez. Yalnızca tanımlı birkaç ifadeyi arar; uyarı "
        "çıkmaması belgenin hukuka uygun olduğunu göstermez. Gerekirse bir avukata danışın."
    )

    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if not records:
        render_empty_state("Belge yok", "Önce Belge Yükleme sayfasından belge kaydedin.")
        return

    document_id = st.selectbox(
        "İncelenecek belge",
        options=list(records),
        format_func=lambda key: f"{document_label(records[key])}",
    )
    pages = container.archive_service.get_content(document_id)
    if not any(page.text.strip() or page.tables for page in pages):
        st.error("Bu belgeden metin okunamadı; tarama yapılamadı.")
        return

    findings = document_findings(pages)
    with st.container(border=True):
        render_card_header("Hukuken İncelenmeli", f"{len(findings)} ifade")
        if not findings:
            st.info("Tanımlı kurallara uyan bir ifade bulunamadı.")
        for place, finding in findings:
            law = LAW_NAMES[finding.law]
            _render_finding(place, finding, law)
            with st.expander(f"Kanun ne diyor? {law} m.{finding.article}"):
                st.text(article_text(finding.law, finding.article) or "Madde metni bulunamadı.")
    st.caption(f"Kanun metinleri mevzuat.gov.tr'den {MEVZUAT_DATE} tarihinde alındı.")
