"""Bilgi Ağı sayfası."""

from __future__ import annotations

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.graph.builder import build_graph, shared_rows
from src.models.enums import EntityType
from src.services.comparison_service import MAX_DOCUMENTS, MIN_DOCUMENTS
from src.services.container import ApplicationContainer
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header


def _figure(graph: nx.Graph) -> go.Figure:
    position = nx.spring_layout(graph, seed=7)
    xs, ys = [], []
    for a, b in graph.edges():
        xs += [position[a][0], position[b][0], None]
        ys += [position[a][1], position[b][1], None]
    figure = go.Figure(
        go.Scatter(x=xs, y=ys, mode="lines", line={"color": "#CBD5E1"}, hoverinfo="skip")
    )
    groups = (
        ("Belge", "#2563EB", 26, lambda n, d: d["kind"] == "belge"),
        ("Ortak bilgi", "#10B981", 18, lambda n, d: d["kind"] != "belge" and graph.degree(n) > 1),
        ("Tek belgede", "#94A3B8", 11, lambda n, d: d["kind"] != "belge" and graph.degree(n) < 2),
    )
    for name, color, size, match in groups:
        nodes = [(n, d) for n, d in graph.nodes(data=True) if match(n, d)]
        if not nodes:
            continue
        figure.add_scatter(
            x=[position[n][0] for n, _ in nodes],
            y=[position[n][1] for n, _ in nodes],
            mode="markers+text",
            name=name,
            marker={"color": color, "size": size},
            text=[d["label"][:28] for _, d in nodes],
            textposition="top center",
            hovertext=[
                d["label"] if d["kind"] == "belge" else f"{d['kind'].label_tr}: {d['label']}"
                for _, d in nodes
            ],
            hoverinfo="text",
        )
    figure.data[0].showlegend = False
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    figure.update_layout(height=560, margin={"l": 0, "r": 0, "t": 10, "b": 0})
    return figure


def render_graph_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Bilgi Ağı",
        description="Belgeleri ve ortak bilgilerini bağlantılı bir ağ olarak gösterir.",
        badge_text="NetworkX",
        badge_tone="green",
    )
    records = {r.id: r for r in container.document_repo.list_all(limit=500)}
    if len(records) < MIN_DOCUMENTS:
        render_empty_state(
            "Ağ için en az iki belge gerekli", "Belge Yükleme sayfasından belge kaydedin."
        )
        return

    selected = st.multiselect(
        "Belgeler",
        options=list(records),
        format_func=lambda key: f"{document_label(records[key])}",
        max_selections=MAX_DOCUMENTS,
    )
    types = st.multiselect(
        "Bilgi türleri",
        options=list(EntityType),
        default=list(EntityType),
        format_func=lambda item: item.label_tr,
    )
    shared_only = st.toggle("Yalnızca ortak bilgileri göster")
    if len(selected) < MIN_DOCUMENTS:
        st.info("En az iki belge seçin.")
        return

    documents = container.comparison_service.load_documents(selected)
    graph = build_graph(documents, set(types), shared_only=shared_only)
    st.plotly_chart(_figure(graph), width="stretch")

    with st.container(border=True):
        rows = shared_rows(graph)
        render_card_header("Ortak Bilgiler", f"{len(rows)} bağlantı noktası")
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.write("Seçilen belgeler arasında ortak bilgi bulunamadı.")
