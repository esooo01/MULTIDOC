"""Dosya güvenliği doğrulama, bütünlük özeti ve temel gizlilik yardımcıları."""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path

from src.core.exceptions import DocumentValidationError

_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)

_PDF_SIGNATURE = b"%PDF-"
_ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
_MAX_ZIP_RATIO = 100.0
_MAX_ZIP_ENTRIES = 5000

_TR_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "C",
        "ğ": "g",
        "Ğ": "G",
        "ı": "i",
        "İ": "I",
        "ö": "o",
        "Ö": "O",
        "ş": "s",
        "Ş": "S",
        "ü": "u",
        "Ü": "U",
    }
)


@dataclass(frozen=True)
class ValidatedFileInfo:
    """Güvenlik doğrulamasından geçmiş dosya özeti."""

    original_filename: str
    safe_filename: str
    extension: str
    size_bytes: int
    sha256: str


def compute_sha256(content: bytes) -> str:
    """Veri baytları için SHA-256 özeti (hex) hesaplar."""
    return hashlib.sha256(content).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Dosya adını path traversal ve işletim sistemi risklerine karşı temizler."""
    if not filename or "\x00" in filename:
        raise DocumentValidationError("Geçersiz veya boş dosya adı.")

    # Hem Unix hem Windows ayırıcılarını dikkate alarak yalnızca taban adı al.
    normalized = filename.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise DocumentValidationError(
            "Dosya adında dizin geçişi ('..') tespit edildi.",
            details={"filename": filename},
        )
    base_name = normalized.rsplit("/", 1)[-1].strip()
    if not base_name or base_name in {".", ".."}:
        raise DocumentValidationError("Geçersiz dosya adı.")

    path = Path(base_name)
    raw_stem = path.stem.translate(_TR_MAP)
    raw_ext = path.suffix.lower()

    ascii_stem = unicodedata.normalize("NFKD", raw_stem).encode("ascii", "ignore").decode("ascii")
    clean_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", ascii_stem).strip("._-")
    if not clean_stem:
        clean_stem = "belge"
    if clean_stem.upper() in _WINDOWS_RESERVED_NAMES:
        clean_stem = f"file_{clean_stem}"

    # Çok uzun dosya adlarını kırp.
    clean_stem = clean_stem[:120]
    clean_ext = re.sub(r"[^a-z0-9.]", "", raw_ext)
    return f"{clean_stem}{clean_ext}"


def _validate_ooxml_zip(
    content: bytes,
    *,
    required_entry: str,
    extension: str,
    max_uncompressed_bytes: int,
) -> None:
    """DOCX/XLSX gibi OOXML arşivlerinin bütünlüğünü ve zip-bomb güvenliğini doğrular."""
    if not content.startswith(_ZIP_SIGNATURES):
        raise DocumentValidationError(
            f"{extension} dosyasının imzası (magic bytes) geçersiz.",
            details={"extension": extension},
        )
    try:
        with zipfile.ZipFile(io.BytesIO(content), mode="r") as archive:
            infos = archive.infolist()
            if len(infos) > _MAX_ZIP_ENTRIES:
                raise DocumentValidationError(
                    "Belge arşivi izin verilen maksimum bileşen sayısını aşıyor."
                )
            names = set()
            total_uncompressed = 0
            for info in infos:
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):
                    raise DocumentValidationError("Belge arşivi güvensiz dosya yolu içeriyor.")
                names.add(name)
                total_uncompressed += max(0, info.file_size)
                if total_uncompressed > max_uncompressed_bytes:
                    raise DocumentValidationError(
                        "Belgenin açılmış boyutu güvenlik sınırını aşıyor (olası zip-bomb)."
                    )
                if info.compress_size > 0:
                    ratio = info.file_size / info.compress_size
                    if ratio > _MAX_ZIP_RATIO and info.file_size > 1024 * 1024:
                        raise DocumentValidationError(
                            "Belge arşivinde olağandışı sıkıştırma oranı tespit edildi."
                        )
            if required_entry not in names:
                raise DocumentValidationError(
                    f"Dosya geçerli bir {extension} yapısı içermiyor ({required_entry} eksik)."
                )
    except zipfile.BadZipFile as exc:
        raise DocumentValidationError(
            f"{extension} dosyası bozuk veya geçersiz bir ZIP arşivi."
        ) from exc


def validate_uploaded_file(
    filename: str,
    content: bytes,
    *,
    allowed_extensions: tuple[str, ...] = (".pdf", ".docx", ".xlsx"),
    max_file_size_bytes: int = 25 * 1024 * 1024,
    max_uncompressed_zip_bytes: int = 100 * 1024 * 1024,
) -> ValidatedFileInfo:
    """Yüklenen belgenin adını, uzantısını, boyutunu ve gerçek dosya imzasını doğrular."""
    safe_name = sanitize_filename(filename)
    extension = Path(safe_name).suffix.lower()

    allowed = {ext.lower() for ext in allowed_extensions}
    if not extension or extension not in allowed:
        raise DocumentValidationError(
            f"Desteklenmeyen dosya uzantısı: {extension or '(yok)'}. "
            f"İzin verilenler: {', '.join(sorted(allowed))}",
            details={"filename": safe_name, "extension": extension},
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise DocumentValidationError(
            "Boş dosya yüklenemez.",
            details={"filename": safe_name},
        )
    if size_bytes > max_file_size_bytes:
        max_mb = max_file_size_bytes / (1024 * 1024)
        raise DocumentValidationError(
            f"Dosya boyutu ({size_bytes / (1024 * 1024):.2f} MB) sınırı aşıyor (maks. {max_mb:.0f} MB).",
            details={"filename": safe_name, "size_bytes": size_bytes},
        )

    if extension == ".pdf":
        # PDF imzası genellikle ilk 1024 bayt içinde yer alır (PDF standardı).
        if _PDF_SIGNATURE not in content[:1024]:
            raise DocumentValidationError(
                "PDF dosyasının imzası (%PDF-) bulunamadı; dosya geçersiz veya bozuk olabilir.",
                details={"filename": safe_name},
            )
    elif extension == ".docx":
        _validate_ooxml_zip(
            content,
            required_entry="word/document.xml",
            extension=".docx",
            max_uncompressed_bytes=max_uncompressed_zip_bytes,
        )
    elif extension == ".xlsx":
        _validate_ooxml_zip(
            content,
            required_entry="xl/workbook.xml",
            extension=".xlsx",
            max_uncompressed_bytes=max_uncompressed_zip_bytes,
        )

    return ValidatedFileInfo(
        original_filename=filename,
        safe_filename=safe_name,
        extension=extension,
        size_bytes=size_bytes,
        sha256=compute_sha256(content),
    )


def ensure_within_directory(target_path: Path, base_directory: Path) -> Path:
    """Hedef yolun izin verilen temel dizin dışına çıkmasını engeller."""
    resolved_base = base_directory.resolve()
    resolved_target = target_path.resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise DocumentValidationError(
            "Güvenli olmayan dosya yolu: hedef dizin dışına erişim engellendi."
        ) from exc
    return resolved_target


def mask_sensitive_value(value: str, *, visible_chars: int = 4) -> str:
    """IBAN, vergi no veya anahtar gibi değerleri rapor/log gösterimi için maskeler."""
    cleaned = value.strip()
    if len(cleaned) <= visible_chars * 2:
        return "*" * len(cleaned)
    return f"{cleaned[:visible_chars]}{'*' * (len(cleaned) - visible_chars * 2)}{cleaned[-visible_chars:]}"
