"""Belgeler ve çıkarılan bilgilerden bilgi ağı kurar (Aşama 9)."""

from __future__ import annotations

import networkx as nx

from src.detection.rules import DocumentContent
from src.models.enums import EntityType


def build_graph(
    documents: list[DocumentContent],
    types: set[EntityType] | None = None,
    *,
    shared_only: bool = False,
) -> nx.Graph:
    """Belge düğümlerini, içlerinde geçen bilgi düğümlerine bağlar."""
    graph = nx.Graph()
    for doc in documents:
        doc_node = ("belge", doc.document_id)
        graph.add_node(doc_node, kind="belge", label=doc.name)
        for entity in doc.entities:
            if types is not None and entity.entity_type not in types:
                continue
            node = (entity.entity_type.value, entity.normalized_value)
            if node not in graph:
                graph.add_node(node, kind=entity.entity_type, label=entity.raw_value)
            graph.add_edge(doc_node, node)
    if shared_only:
        graph.remove_nodes_from(
            [n for n, d in graph.nodes(data=True) if d["kind"] != "belge" and graph.degree(n) < 2]
        )
    return graph


def shared_rows(graph: nx.Graph) -> list[dict[str, str]]:
    """En az iki belgede geçen bilgileri listeler."""
    rows = [
        {
            "Tür": data["kind"].label_tr,
            "Değer": data["label"],
            "Belgeler": ", ".join(sorted(graph.nodes[d]["label"] for d in graph.neighbors(node))),
        }
        for node, data in graph.nodes(data=True)
        if data["kind"] != "belge" and graph.degree(node) >= 2
    ]
    return sorted(rows, key=lambda row: (row["Tür"], row["Değer"]))
