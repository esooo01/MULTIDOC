"""Plotly ile gerçek veritabanı dağılım grafikleri."""

from __future__ import annotations

import plotly.graph_objects as go

from src.models.enums import RiskLevel

_RISK_COLORS: dict[str, str] = {
    RiskLevel.LOW.value: "#10B981",
    RiskLevel.MEDIUM.value: "#F59E0B",
    RiskLevel.HIGH.value: "#EA580C",
    RiskLevel.CRITICAL.value: "#DC2626",
}

_RISK_LABELS: dict[str, str] = {
    RiskLevel.LOW.value: "Düşük",
    RiskLevel.MEDIUM.value: "Orta",
    RiskLevel.HIGH.value: "Yüksek",
    RiskLevel.CRITICAL.value: "Kritik",
}

_DOC_PALETTE: list[str] = [
    "#2563EB",
    "#0EA5E9",
    "#4F46E5",
    "#0D9488",
    "#64748B",
    "#3B82F6",
    "#1D4ED8",
]


def build_risk_distribution_figure(risk_distribution: dict[str, int]) -> go.Figure:
    """Risk seviyesine göre gerçek bulgu/eksik dağılım çubuk grafiği üretir."""
    keys = [RiskLevel.LOW.value, RiskLevel.MEDIUM.value, RiskLevel.HIGH.value, RiskLevel.CRITICAL.value]
    labels = [_RISK_LABELS[k] for k in keys]
    values = [int(risk_distribution.get(k, 0)) for k in keys]
    colors = [_RISK_COLORS[k] for k in keys]

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker_color=colors,
                marker_line_width=0,
                text=[str(v) for v in values],
                textposition="outside",
                hovertemplate="%{x}: <b>%{y}</b> kayıt<extra></extra>",
            )
        ]
    )
    max_val = max(values) if values else 0
    fig.update_layout(
        margin=dict(l=10, r=10, t=18, b=10),
        height=245,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#334155", size=12),
        xaxis=dict(showgrid=False, linecolor="#E2E8F0"),
        yaxis=dict(
            showgrid=True,
            gridcolor="#F1F5F9",
            zeroline=False,
            dtick=1 if max_val <= 6 else None,
            range=[0, max(3, max_val * 1.25)],
        ),
        showlegend=False,
    )
    return fig


def build_doc_type_distribution_figure(doc_type_distribution: dict[str, int]) -> go.Figure:
    """Belge türlerine göre gerçek halka (donut) dağılım grafiği üretir."""
    labels = list(doc_type_distribution.keys())
    values = [int(v) for v in doc_type_distribution.values()]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.58,
                marker=dict(colors=_DOC_PALETTE[: len(labels)], line=dict(color="#FFFFFF", width=2)),
                textinfo="percent",
                hovertemplate="%{label}: <b>%{value}</b> belge (%{percent})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=8, r=8, t=12, b=12),
        height=245,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#334155", size=12),
        legend=dict(orientation="h", yanchor="top", y=-0.04, xanchor="center", x=0.5),
    )
    return fig


def risk_color(level: str) -> str:
    """Risk düzeyinin rengini döndürür."""
    return _RISK_COLORS.get(level, "#64748B")


def build_risk_gauge_figure(score: float, color: str) -> go.Figure:
    """0-100 risk puanı için yarım daire gösterge üretir."""
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number=dict(prefix="%", valueformat=".1f", font=dict(color=color)),
            gauge=dict(axis=dict(range=[0, 100]), bar=dict(color=color), bgcolor="#F1F5F9", borderwidth=0),
        )
    )
    fig.update_layout(
        margin=dict(l=30, r=30, t=20, b=10),
        height=245,
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#334155", size=12),
    )
    return fig
