"""Analiz oturumu, bulgu, eksik öğe, risk değerlendirmesi ve rapor modelleri."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from src.models.document import SourceRef, utc_now_iso
from src.models.enums import AnalysisStatus, DocumentType, FindingType, RiskLevel


@dataclass
class Finding:
    """Tespit edilen tutarsızlık, çelişki veya sürüm değişikliği bulgusu."""

    finding_type: FindingType
    title: str
    description: str
    risk_level: RiskLevel
    rationale: str
    confidence: float
    sources: list[SourceRef] = field(default_factory=list)
    recommendation: str = ""
    analysis_method: str = "rule"  # rule | embedding | llm | hybrid
    id: str = field(default_factory=lambda: uuid4().hex)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence 0.0 ile 1.0 arasında olmalıdır: {self.confidence}")


@dataclass
class MissingItem:
    """Eksik bilgi veya eksik belge tespiti."""

    item_kind: str  # "info" | "document"
    requirement_name: str
    description: str
    risk_level: RiskLevel
    rationale: str
    target_doc_type: DocumentType | None = None
    source: SourceRef | None = None
    id: str = field(default_factory=lambda: uuid4().hex)


@dataclass
class RiskAssessment:
    """Bir analiz oturumu için özet risk değerlendirmesi."""

    overall_level: RiskLevel
    risk_score: float  # 0–100
    counts_by_level: dict[str, int] = field(default_factory=dict)
    summary: str = ""

    def __post_init__(self) -> None:
        if not 0.0 <= self.risk_score <= 100.0:
            raise ValueError(f"risk_score 0 ile 100 arasında olmalıdır: {self.risk_score}")


@dataclass
class AnalysisRun:
    """Veritabanında saklanan tekil analiz oturumu."""

    title: str
    document_ids: list[str] = field(default_factory=list)
    status: AnalysisStatus = AnalysisStatus.PENDING
    ai_enabled: bool = False
    ai_provider: str = "none"
    summary: dict[str, Any] = field(default_factory=dict)
    error_message: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=utc_now_iso)
    completed_at: str | None = None


@dataclass
class ReportRecord:
    """Oluşturulan PDF raporunun veritabanı kaydı."""

    analysis_run_id: str
    file_path: str
    sha256: str
    report_format: str = "pdf"
    size_bytes: int = 0
    id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=utc_now_iso)
