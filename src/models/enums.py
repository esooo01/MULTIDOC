"""Uygulama genelinde kullanılan domain Enum tanımları."""

from __future__ import annotations

from enum import Enum


class DocumentType(str, Enum):
    """Belge iş türü (eksik belge kontrolü ve kural setleri için)."""

    CONTRACT = "sozlesme"
    INVOICE = "fatura"
    PROTOCOL = "protokol"
    PAYMENT_PLAN = "odeme_plani"
    OFFER = "teklif"
    DELIVERY_NOTE = "irsaliye"
    REPORT = "rapor"
    APPENDIX = "ek_belge"
    POWER_OF_ATTORNEY = "vekaletname"
    TAX_CERTIFICATE = "vergi_levhasi"
    OTHER = "diger"

    @property
    def label_tr(self) -> str:
        return {
            self.CONTRACT: "Sözleşme",
            self.INVOICE: "Fatura",
            self.PROTOCOL: "Protokol",
            self.PAYMENT_PLAN: "Ödeme Planı",
            self.OFFER: "Teklif",
            self.DELIVERY_NOTE: "İrsaliye",
            self.REPORT: "Rapor",
            self.APPENDIX: "Ek Belge",
            self.POWER_OF_ATTORNEY: "Vekâletname",
            self.TAX_CERTIFICATE: "Vergi Levhası",
            self.OTHER: "Diğer",
        }[self]


class FileFormat(str, Enum):
    """Desteklenen dosya formatları."""

    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"

    @classmethod
    def from_extension(cls, extension: str) -> FileFormat:
        cleaned = extension.lower().lstrip(".")
        try:
            return cls(cleaned)
        except ValueError as exc:
            raise ValueError(f"Desteklenmeyen dosya formatı: {extension!r}") from exc


class RiskLevel(str, Enum):
    """Risk sınıflandırma düzeyleri."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def label_tr(self) -> str:
        return {
            self.LOW: "Düşük",
            self.MEDIUM: "Orta",
            self.HIGH: "Yüksek",
            self.CRITICAL: "Kritik",
        }[self]

    @property
    def severity_weight(self) -> int:
        return {
            self.LOW: 1,
            self.MEDIUM: 2,
            self.HIGH: 3,
            self.CRITICAL: 4,
        }[self]


class EntityType(str, Enum):
    """Belgelerden otomatik çıkarılacak bilgi kategorileri."""

    PERSON = "kisi"
    ORGANIZATION = "kurum"
    DATE = "tarih"
    AMOUNT = "tutar"
    ADDRESS = "adres"
    CLAUSE = "sozlesme_maddesi"
    OBLIGATION = "yukumluluk"
    PAYMENT_INFO = "odeme_bilgisi"
    DOCUMENT_NUMBER = "belge_numarasi"
    TAX_ID = "vergi_kimlik_no"
    IBAN = "iban"
    OTHER = "diger"

    @property
    def label_tr(self) -> str:
        return {
            self.PERSON: "Kişi",
            self.ORGANIZATION: "Kurum",
            self.DATE: "Tarih",
            self.AMOUNT: "Parasal Tutar",
            self.ADDRESS: "Adres",
            self.CLAUSE: "Sözleşme Maddesi",
            self.OBLIGATION: "Yükümlülük",
            self.PAYMENT_INFO: "Ödeme Bilgisi",
            self.DOCUMENT_NUMBER: "Belge Numarası",
            self.TAX_ID: "Vergi/Kimlik No",
            self.IBAN: "IBAN",
            self.OTHER: "Diğer",
        }[self]


class FindingType(str, Enum):
    """Tespit edilen sorun/bulgu kategorileri."""

    INCONSISTENCY = "tutarsizlik"
    SEMANTIC_CONTRADICTION = "anlamsal_celiski"
    MISSING_INFO = "eksik_bilgi"
    MISSING_DOCUMENT = "eksik_belge"
    VERSION_CHANGE = "surum_degisikligi"
    DUPLICATE = "mukerrer_kayit"


class DocumentStatus(str, Enum):
    """Belge işleme durumu."""

    UPLOADED = "yuklendi"
    PARSED = "okundu"
    FAILED = "hata"
    ARCHIVED = "arsivlendi"


class AnalysisStatus(str, Enum):
    """Analiz oturumu durumu."""

    PENDING = "bekliyor"
    RUNNING = "calisiyor"
    COMPLETED = "tamamlandi"
    FAILED = "hata"
