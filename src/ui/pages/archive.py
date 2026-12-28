"""Belge Arşivi sayfası — SQLite üzerindeki gerçek belge kayıtları."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.core.text import search_key
from src.models.document import DocumentRecord, SourceRef, TableData
from src.models.enums import DocumentType
from src.services.container import ApplicationContainer
from src.ui.components import document_label, render_card_header, render_empty_state, render_page_header
from src.ui.constants import format_file_size


def render_archive_page(container: ApplicationContainer) -> None:
    """Veritabanındaki gerçek belge kayıtlarını filtreli tablo halinde gösterir."""
    render_page_header(
        title="Belge Arşivi",
        description="Kayıtlı belgeleri format ve belge türüne göre inceleyin.",
        badge_text="Arşiv",
        badge_tone="green",
    )

    records = container.document_repo.list_all(limit=500)
    if not records:
        render_empty_state(
            "Arşivde henüz kayıtlı belge bulunmuyor",
            "Belge Yükleme sayfasından kaydettiğiniz belgeler bu tabloda listelenir.",
            icon="▤",
        )
        return

    all_formats = sorted({r.file_format.value.upper() for r in records})
    all_types = sorted({r.doc_type.label_tr for r in records})

    col_f1, col_f2, col_f3 = st.columns([1.4, 1.0, 1.0])
    search_query = col_f1.text_input("Belge adında ara", placeholder="Örn: sozlesme")
    selected_formats = col_f2.multiselect("Format", options=all_formats, default=all_formats)
    selected_types = col_f3.multiselect("Belge Türü", options=all_types, default=all_types)

    filtered = [
        r
        for r in records
        if r.file_format.value.upper() in selected_formats
        and r.doc_type.label_tr in selected_types
        and (not search_query.strip() or search_key(search_query.strip()) in search_key(r.original_filename))
    ]

    with st.container(border=True):
        render_card_header("Kayıtlı Belgeler", f"{len(filtered)} / {len(records)} kayıt gösteriliyor")
        if not filtered:
            render_empty_state(
                "Filtreye uygun belge bulunamadı",
                "Arama ifadesini veya seçili format/tür filtrelerini genişletin.",
            )
            return

        df = pd.DataFrame(
            [
                {
                    "Belge Adı": r.original_filename,
                    "Tür": r.doc_type.label_tr,
                    "Format": r.file_format.value.upper(),
                    "Boyut": format_file_size(r.size_bytes),
                    "Sayfa": r.page_count,
                    "Sürüm": f"v{r.version_number}",
                    "Durum": {"yuklendi": "Yüklendi", "okundu": "Okundu", "hata": "Hata", "arsivlendi": "Arşivlendi"}.get(r.status.value, r.status.value),
                    "Kayıt Tarihi": r.created_at.replace("T", " ")[:16],
                    "SHA-256": r.sha256[:12] + "…",
                }
                for r in filtered
            ]
        )
        st.dataframe(df, width="stretch", hide_index=True)

    _render_content(container, filtered)


def _render_content(container: ApplicationContainer, records: list[DocumentRecord]) -> None:
    """Seçilen belgenin okunan metnini ve tablolarını gösterir."""
    with st.container(border=True):
        render_card_header("Belge İçeriği", "Okunan metin ve tablolar")
        by_id = {r.id: r for r in records}
        document_id = st.selectbox(
            "Belge",
            options=list(by_id),
            format_func=lambda key: (
                f"{document_label(by_id[key])} [{by_id[key].doc_type.label_tr}]"
            ),
        )
        selected_record = by_id[document_id]
        doc_types = list(DocumentType)
        t_col, b_col = st.columns([3, 1])
        with t_col:
            new_type = st.selectbox(
                "Belge Türü",
                options=doc_types,
                index=doc_types.index(selected_record.doc_type),
                format_func=lambda dt: dt.label_tr,
                key=f"archive_type_{document_id}",
            )
        with b_col:
            st.write("")
            if st.button("Türü Güncelle", key=f"archive_type_save_{document_id}"):
                if container.document_repo.update_doc_type(document_id, new_type):
                    st.success(f"Belge türü güncellendi: {new_type.label_tr}")
                    st.rerun()

        sure = st.checkbox(
            "Bu belgeyi, onu içeren analizleri ve raporları kalıcı olarak silmek istiyorum",
            key=f"delete_ok_{document_id}",
        )
        if st.button("Belgeyi Sil", disabled=not sure, key=f"delete_{document_id}"):
            container.archive_service.delete_document(document_id)
            st.rerun()

        pages = container.archive_service.get_content(document_id)
        if not pages:
            st.info("Bu belgede okunabilir içerik yok.")
            return

        position = st.selectbox(
            "Sayfa / Bölüm",
            options=range(len(pages)),
            format_func=lambda i: pages[i].page_label or str(i + 1),
            key=f"page_{document_id}",
        )
        _render_entities(container, document_id)

        page = pages[position]
        st.text_area(
            "Metin", page.text, height=250, disabled=True, key=f"text_{document_id}_{position}"
        )
        for table in page.tables:
            st.caption(table.title)
            st.dataframe(_to_frame(table), width="stretch", hide_index=True)


def _render_entities(container: ApplicationContainer, document_id: str) -> None:
    """Belgeden çıkarılan bilgileri kaynak konumuyla listeler."""
    st.markdown("**Çıkarılan Bilgiler**")
    if st.button("Bilgileri Çıkar / Yenile", key=f"extract_{document_id}"):
        container.archive_service.extract_entities(document_id)

    entities = container.archive_service.get_entities(document_id)
    if not entities:
        st.caption("Henüz çıkarılmış bilgi yok.")
        return

    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Tür": "E-posta" if e.attributes.get("kind") == "email" else e.entity_type.label_tr,
                    "Değer": e.normalized_value,
                    "Konum": _location(e.source),
                    "Güven": f"%{e.confidence * 100:.0f}",
                    "Kaynak Metin": e.source.excerpt,
                }
                for e in entities
            ]
        ),
        width="stretch",
        hide_index=True,
    )


def _location(source: SourceRef) -> str:
    if source.page_number is not None:
        return f"Sayfa {source.page_number}"
    return source.sheet_name or source.section or "-"


def _to_frame(table: TableData) -> pd.DataFrame:
    """Boş veya yinelenen başlıkları benzersiz sütun adlarına çevirir."""
    width = max([len(table.headers), *(len(row) for row in table.rows)])
    columns: list[str] = []
    for i in range(width):
        base = (table.headers[i] if i < len(table.headers) else "") or f"Sütun {i + 1}"
        name, n = base, 2
        while name in columns:
            name, n = f"{base} ({n})", n + 1
        columns.append(name)
    rows = [row + [""] * (width - len(row)) for row in table.rows]
    return pd.DataFrame(rows, columns=columns)
