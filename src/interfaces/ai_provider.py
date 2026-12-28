"""LLM ve embedding sağlayıcı arayüzleri ile çevrimdışı fallback sınıfları."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseLLMProvider(ABC):
    """LLM entegrasyonu için soyut sağlayıcı arayüzü."""

    provider_name: str = "base"

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Sağlayıcının etkin ve kullanılabilir olup olmadığını belirtir."""

    @abstractmethod
    def analyze_text(self, system_prompt: str, user_prompt: str) -> str:
        """Metni analiz edip ham yanıt döndürür."""

    def analyze_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Yapılandırılmış JSON yanıtı gereken analizlerde alt sınıflarca override edilebilir."""
        raise NotImplementedError("Bu sağlayıcı yapılandırılmış JSON çıktısını desteklemiyor.")


class BaseEmbeddingProvider(ABC):
    """Embedding tabanlı anlamsal karşılaştırma sağlayıcısı arayüzü."""

    provider_name: str = "base"

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Sağlayıcının etkin ve kullanılabilir olup olmadığını belirtir."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Verilen metin listesi için vektör temsilleri üretir."""


class NullLLMProvider(BaseLLMProvider):
    """API anahtarı veya bağlantı olmadığında kullanılan güvenli çevrimdışı sağlayıcı."""

    provider_name: str = "none"

    @property
    def is_available(self) -> bool:
        return False

    def analyze_text(self, system_prompt: str, user_prompt: str) -> str:
        raise RuntimeError(
            "LLM sağlayıcısı yapılandırılmamış. Sistem çevrimdışı (kural tabanlı) modda çalışmaktadır."
        )


class NullEmbeddingProvider(BaseEmbeddingProvider):
    """Embedding modeli yapılandırılmadığında kullanılan güvenli çevrimdışı sağlayıcı."""

    provider_name: str = "none"

    @property
    def is_available(self) -> bool:
        return False

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("Embedding sağlayıcısı yapılandırılmamış.")
