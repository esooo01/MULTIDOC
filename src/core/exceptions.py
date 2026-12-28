"""Uygulama genelinde kullanılan özel istisna hiyerarşisi."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Tüm uygulama istisnalarının temel sınıfı."""

    error_code: str = "APP_ERROR"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code
        self.details: dict[str, Any] = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Hata bilgisini güvenli ve yapılandırılmış sözlüğe dönüştürür."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


class ConfigurationError(AppError):
    """Geçersiz veya eksik yapılandırma hatası."""

    error_code = "CONFIG_ERROR"


class SecurityValidationError(AppError):
    """Dosya güvenliği veya giriş doğrulama ihlali."""

    error_code = "SECURITY_VALIDATION_ERROR"


class DocumentValidationError(SecurityValidationError):
    """Geçersiz belge formatı, boyutu, adı veya içeriği."""

    error_code = "DOCUMENT_VALIDATION_ERROR"


class DocumentParseError(AppError):
    """Belge okuma veya OCR sırasında oluşan hata."""

    error_code = "DOCUMENT_PARSE_ERROR"


class ExtractionError(AppError):
    """Bilgi çıkarımı sırasında oluşan hata."""

    error_code = "EXTRACTION_ERROR"


class AnalysisError(AppError):
    """Karşılaştırma, tutarsızlık veya risk analizi hatası."""

    error_code = "ANALYSIS_ERROR"


class DatabaseError(AppError):
    """Veritabanı bağlantı, şema veya sorgu hatası."""

    error_code = "DATABASE_ERROR"


class EntityNotFoundError(DatabaseError):
    """İstenen kayıt veritabanında bulunamadığında fırlatılır."""

    error_code = "ENTITY_NOT_FOUND"


class AIProviderError(AppError):
    """LLM veya embedding sağlayıcı hatası."""

    error_code = "AI_PROVIDER_ERROR"


class ReportGenerationError(AppError):
    """PDF rapor oluşturma hatası."""

    error_code = "REPORT_GENERATION_ERROR"
