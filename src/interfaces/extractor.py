"""Otomatik bilgi çıkarıcılar için soyut temel sınıf."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.models.document import ParsedDocument
from src.models.entity import ExtractedEntity


class BaseEntityExtractor(ABC):
    """Kural tabanlı, NLP veya LLM destekli bilgi çıkarıcıların ortak arayüzü."""

    @abstractmethod
    def extract(self, document: ParsedDocument) -> list[ExtractedEntity]:
        """Okunmuş belgeden yapılandırılmış varlıkları çıkarır."""
