"""Seçilen sorunun kaynak satırlarını belgeler yan yana olacak şekilde gösterir."""

from __future__ import annotations

from html import escape

import streamlit as st

from src.detection.evidence import find_evidence
from src.ui.components import render_card_header


def render_evidence(issues, documents) -> None:
    found = [(issue, rows) for issue in issues if (rows := find_evidence(issue, documents))]
    if not found:
        return
    with st.container(border=True):
        render_card_header("Sorunun Kaynağı", "Farklı değerler sarı ile işaretlidir")
        index = st.selectbox(
            "Sorun seçin", range(len(found)), format_func=lambda i: found[i][0].title, key="evidence_issue"
        )
        rows = found[index][1]
        names = list(dict.fromkeys(row.document for row in rows))
        for start in range(0, len(names), 2):
            for column, name in zip(st.columns(2), names[start : start + 2]):
                with column:
                    st.text(name)
                    for row in (r for r in rows if r.document == name):
                        # Belge içeriği HTML'e girdiği için kaçışlanır.
                        line = " | ".join(
                            f'<mark style="background:#FDE68A;color:#1E293B">{escape(c)}</mark>' if m else escape(c)
                            for c, m in zip(row.cells, row.marked)
                            if c.strip()
                        )
                        st.markdown(
                            f'<div class="md-doc" style="border:1px solid #CBD5E1;border-radius:8px;padding:8px 12px;'
                            f'margin-bottom:8px;background:#FFFFFF;color:#1E293B">'
                            f'<small style="color:#64748B">{escape(row.place)}</small><br>{line}</div>',
                            unsafe_allow_html=True,
                        )
