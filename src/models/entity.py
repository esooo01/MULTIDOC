"""Belgelerden çıkarılan yapılandırılmış varlık (entity) modeli."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from src.models.document import SourceRef
from src.models.enums import EntityType


@dataclass
class ExtractedEntity:
    """Belgeden çıkarılan tekil bilgi birimi ve kaynak konumu."""

    entity_type: EntityType
    raw_value: str
    normalized_value: str
    source: SourceRef
    confidence: float = 1.0
    extraction_method: str = "rule"  # rule | nlp | llm | hybrid
    id: str = field(default_factory=lambda: uuid4().hex)
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence 0.0 ile 1.0 arasında olmalıdır: {self.confidence}")
