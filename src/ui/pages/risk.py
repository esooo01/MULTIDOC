"""Risk Analizi sayfası."""

from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from src.risk.scorer import POINTS, decide
from src.services.comparison_service import MAX_DOCUMENTS
from src.services.container import ApplicationContainer
from src.ui.charts import build_risk_distribution_figure, build_risk_gauge_figure, risk_color
from src.ui.templates import select_template
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


def render_risk_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Risk Analizi",
        description="Bulunan sorunları derecelendirir ve 0–100 arası risk puanı verir.",
        badge_text="Kural Tabanlı",
        badge_tone="green",
    )

    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if not records:
        render_empty_state(
            "Analiz için en az bir belge gerekli", "Belge Yükleme sayfasından belge kaydedin."
        )
        return

    selected = st.multiselect(
        "Analiz edilecek belge veya belgeler",
        options=list(records),
        format_func=lambda key: f"{document_label(records[key])}",
        max_selections=MAX_DOCUMENTS,
        key="risk_selected",
    )
    template = select_template(container, "risk_template")
    if st.button("Riski Hesapla", type="primary", disabled=not selected):
        st.session_state["risk_result"] = ((selected, template), container.risk_service.analyze(selected, template))

    if len(selected) == 1:
        st.caption("Tek belgede belgeler arası çelişki kontrolü yapılamaz.")

    saved = st.session_state.get("risk_result")
    if not saved or saved[0] != (selected, template):
        return
    assessment, rows = saved[1]

    _render_decision(rows)

    gauge, chart = st.columns(2)
    level_text = assessment.overall_level.label_tr if rows else "Yok"
    with gauge.container(border=True):
        render_card_header("Risk Puanı", f"Genel düzey: {level_text} · {len(rows)} sorun")
        color = risk_color(assessment.overall_level.value) if rows else "#10B981"
        st.plotly_chart(build_risk_gauge_figure(assessment.risk_score, color), width="stretch")
    with chart.container(border=True):
        render_card_header("Sorun Dağılımı", "Düzeylere göre")
        counts = Counter(row.level.value for row in rows)
        st.plotly_chart(build_risk_distribution_figure(counts), width="stretch")
    st.caption(
        f"Ham toplam: {sum(POINTS[row.level] for row in rows)} puan. "
        "Her sorun kalan payın bir kısmını doldurur: Düşük %5, Orta %15, Yüksek %30, Kritik %50."
    )

    if not rows:
        st.success(assessment.summary)
        return
    render_card_header("Risk Listesi", "En ağır sorun üstte")
    if len(rows) > 100:
        st.info(f"En ağır 100 sorun gösteriliyor (toplam {len(rows)}). Tamamı PDF raporunda.")
    for row in rows[:100]:
        color = risk_color(row.level.value)
        # Belge içeriği HTML'e girdiği için tüm metinler kaçışlanır.
        st.markdown(
            f'<div class="md-doc" style="border:1px solid #E2E8F0;border-left:6px solid {color};'
            f'border-radius:8px;padding:12px 16px;margin-bottom:10px;background:#F8F8FE;color:#334155">'
            f'<span style="background:{color};color:#FFFFFF;border-radius:999px;padding:2px 10px;'
            f'font-size:12px;font-weight:600">{escape(row.level.label_tr)}</span> '
            f'<b>{escape(str(row.title))}</b>'
            f'<div style="margin-top:6px">{escape(str(row.rationale))}</div>'
            f'<div style="font-size:13px;color:#64748B">{escape(str(row.details))}</div></div>',
            unsafe_allow_html=True,
        )


def _render_decision(rows) -> None:
    """Sonucu tek bakışta gösterir: karar etiketi ve en ağır üç sorun."""
    label, color = decide([row.level for row in rows])
    items = "".join(
        f"<li><b>{escape(row.level.label_tr)}:</b> {escape(str(row.title))}</li>"
        for row in rows[:3]
    )
    body = f"<ol style='margin:10px 0 0'>{items}</ol>" if items else ""
    # Başlıklar dosya adı içerebildiği için kaçışlanır.
    st.markdown(
        f'<div style="border:2px solid {color};border-radius:12px;padding:18px 22px;'
        f'margin-bottom:16px;background:#FFFFFF;color:#334155">'
        f'<div style="font-size:30px;font-weight:700;color:{color}">{label}</div>'
        f"{body}"
        f'<div style="font-size:12px;color:#64748B;margin-top:10px">Kural tabanlı öneridir; '
        f"son kararı belgeyi inceleyen kişi verir.</div></div>",
        unsafe_allow_html=True,
    )
