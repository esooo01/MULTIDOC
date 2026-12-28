"""Analiz ve tespit motorları için soyut temel sınıf."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from src.models.analysis import Finding, MissingItem
from src.models.document import ParsedDocument
from src.models.entity import ExtractedEntity


@dataclass
class AnalysisContext:
    """Analiz modüllerine aktarılan ortak bağlam nesnesi."""

    documents: list[ParsedDocument]
    entities_by_doc: dict[str, list[ExtractedEntity]] = field(default_factory=dict)
    required_doc_types: list[str] = field(default_factory=list)


@dataclass
class AnalysisOutput:
    """Bir analiz modülünün ürettiği bulgu ve eksik öğe çıktısı."""

    findings: list[Finding] = field(default_factory=list)
    missing_items: list[MissingItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class BaseAnalyzer(ABC):
    """Karşılaştırma, tutarsızlık, eksik bilgi ve risk analizörleri için arayüz."""

    name: str = "base_analyzer"

    @abstractmethod
    def analyze(self, context: AnalysisContext) -> AnalysisOutput:
        """Verilen belge bağlamı üzerinde gerçek analiz gerçekleştirir."""
