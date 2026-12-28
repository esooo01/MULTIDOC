"""Belge Yükleme sayfası — çoklu sürükle-bırak + gerçek Aşama 1 güvenlik doğrulaması."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.core.exceptions import AppError, DocumentValidationError
from src.core.security import validate_uploaded_file
from src.models.enums import DocumentType
from src.services.container import ApplicationContainer
from src.ui.components import (
    render_card_header,
    render_empty_state,
    render_notice,
    render_page_header,
)
from src.ui.constants import format_file_size

_FILENAME_TYPE_HINTS: tuple[tuple[str, DocumentType], ...] = (
    ("sozlesme", DocumentType.CONTRACT),
    ("sözleşme", DocumentType.CONTRACT),
    ("fatura", DocumentType.INVOICE),
    ("protokol", DocumentType.PROTOCOL),
    ("odeme", DocumentType.PAYMENT_PLAN),
    ("ödeme", DocumentType.PAYMENT_PLAN),
    ("teklif", DocumentType.OFFER),
    ("irsaliye", DocumentType.DELIVERY_NOTE),
    ("rapor", DocumentType.REPORT),
    ("vekalet", DocumentType.POWER_OF_ATTORNEY),
    ("vergi", DocumentType.TAX_CERTIFICATE),
)


def _guess_doc_type(filename: str) -> DocumentType:
    folded = filename.replace("İ", "i").replace("I", "ı").lower()
    for keyword, doc_type in _FILENAME_TYPE_HINTS:
        if keyword in folded:
            return doc_type
    return DocumentType.OTHER


def render_upload_page(container: ApplicationContainer) -> None:
    """Çoklu belge yükleme alanını ve gerçek dosya doğrulama önizlemesini çizer."""
    cfg = container.config

    render_page_header(
        title="Belge Yükleme",
        description="PDF, DOCX ve XLSX formatında birden fazla belgeyi aynı anda sürükleyip bırakın.",
        badge_text="Kayıt Aktif",
        badge_tone="green",
    )

    render_notice(
        "Seçtiğiniz belgeler güvenlik motoru ile "
        "doğrulanır (dosya adı, uzantı, boyut ve dosya bütünlüğü). "
        "Arşive kaydettiğinizde metin ve tablolar okunur. Taranmış PDF sayfaları OCR ile okunur.",
        tone="info",
        icon="ℹ",
    )

    max_mb = cfg.max_file_size_mb
    with st.container(border=True):
        render_card_header(
            "Çoklu Belge Seçim Alanı",
            f"İzin verilenler: PDF, DOCX, XLSX · Maks. {max_mb} MB / dosya",
        )
        uploaded_files = st.file_uploader(
            "Belgelerinizi buraya sürükleyin veya bilgisayardan seçin",
            type=["pdf", "docx", "xlsx"],
            accept_multiple_files=True,
            help=f"Tek seferde en fazla {cfg.max_files_per_batch} belge önerilir. Maksimum dosya boyutu: {max_mb} MB.",
            label_visibility="visible",
        )

    if not uploaded_files:
        render_empty_state(
            "Henüz dosya seçilmedi",
            "Yukarıdaki alana bir veya daha fazla PDF, DOCX ya da XLSX belgesi bırakarak "
            "dosya bilgilerini ve güvenlik doğrulama sonuçlarını görebilirsiniz.",
            icon="↑",
        )
        return

    batch_exceeded = len(uploaded_files) > cfg.max_files_per_batch
    if batch_exceeded:
        st.warning(
            f"Tek seferde en fazla {cfg.max_files_per_batch} belge önerilir "
            f"(seçilen: {len(uploaded_files)})."
        )

    rows: list[dict[str, str]] = []
    valid_count = 0
    invalid_count = 0
    total_size = 0

    for f in uploaded_files:
        raw_bytes = f.getvalue()
        size_bytes = len(raw_bytes)
        total_size += size_bytes
        ext = f.name.rsplit(".", 1)[-1].upper() if "." in f.name else "-"

        try:
            validated = validate_uploaded_file(
                filename=f.name,
                content=raw_bytes,
                allowed_extensions=cfg.allowed_extensions,
                max_file_size_bytes=cfg.max_file_size_bytes,
                max_uncompressed_zip_bytes=cfg.max_uncompressed_zip_bytes,
            )
            valid_count += 1
            rows.append(
                {
                    "Belge Adı": validated.original_filename,
                    "Güvenli Ad": validated.safe_filename,
                    "Format": validated.extension.lstrip(".").upper(),
                    "Boyut": format_file_size(validated.size_bytes),
                    "SHA-256 (Özet)": validated.sha256[:16] + "…",
                    "Doğrulama": "Geçerli",
                    "Açıklama": "İmza ve güvenlik kontrolünden geçti",
                }
            )
        except DocumentValidationError as exc:
            invalid_count += 1
            rows.append(
                {
                    "Belge Adı": f.name,
                    "Güvenli Ad": "-",
                    "Format": ext,
                    "Boyut": format_file_size(size_bytes),
                    "SHA-256 (Özet)": "-",
                    "Doğrulama": "Reddedildi",
                    "Açıklama": exc.message,
                }
            )
        except Exception as exc:
            invalid_count += 1
            container.logger.exception("Belge doğrulama sırasında beklenmeyen hata: %s", f.name)
            rows.append(
                {
                    "Belge Adı": f.name,
                    "Güvenli Ad": "-",
                    "Format": ext,
                    "Boyut": format_file_size(size_bytes),
                    "SHA-256 (Özet)": "-",
                    "Doğrulama": "Hata",
                    "Açıklama": f"Beklenmeyen doğrulama hatası: {type(exc).__name__}",
                }
            )

    summary_cols = st.columns(4)
    summary_cols[0].metric("Seçilen Belge", len(uploaded_files))
    summary_cols[1].metric("Geçerli", valid_count)
    summary_cols[2].metric("Reddedilen", invalid_count)
    summary_cols[3].metric("Toplam Boyut", format_file_size(total_size))

    with st.container(border=True):
        render_card_header("Seçilen Belgeler ve Doğrulama Özeti", "Gerçek zamanlı güvenlik doğrulaması")
        df = pd.DataFrame(rows)
        st.dataframe(df, width="stretch", hide_index=True)

        doc_types = list(DocumentType)
        selected_types: dict[int, DocumentType] = {}
        st.markdown("**Belge Türü Ataması** *(Eksik zorunlu belge kontrolü için kullanılır)*")
        for idx, f in enumerate(uploaded_files):
            default_type = _guess_doc_type(f.name)
            selected_types[idx] = st.selectbox(
                f"{f.name}",
                options=doc_types,
                index=doc_types.index(default_type),
                format_func=lambda dt: dt.label_tr,
                key=f"upload_doc_type_{idx}_{f.name}",
            )

        clicked = st.button(
            "Arşive Kaydet ve Oku",
            disabled=valid_count == 0,
            width="stretch",
            type="primary",
        )

    if clicked:
        with st.spinner("Belgeler okunuyor ve arşivleniyor..."):
            for idx, f in enumerate(uploaded_files):
                _archive_one(container, f.name, f.getvalue(), selected_types[idx])


def _archive_one(
    container: ApplicationContainer,
    name: str,
    content: bytes,
    doc_type: DocumentType = DocumentType.OTHER,
) -> None:
    """Tek dosyayı arşivler; bir dosyanın hatası diğerlerini durdurmaz."""
    try:
        result = container.archive_service.archive(name, content, doc_type=doc_type)
    except AppError as exc:
        st.error(f"{name}: {exc.message}")
        return
    except Exception as exc:
        container.logger.exception("Arşivleme hatası: %s", name)
        st.error(f"{name}: beklenmeyen hata ({type(exc).__name__}).")
        return

    if result.is_duplicate:
        st.warning(f"{name}: bu içerik zaten arşivde ({result.record.original_filename}).")
        return
    st.success(f"{name}: arşivlendi ({doc_type.label_tr}).")
    for warning in result.warnings:
        st.info(f"{name}: {warning}")
