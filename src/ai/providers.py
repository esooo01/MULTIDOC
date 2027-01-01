"""Gerçek HTTP tabanlı LLM / embedding sağlayıcıları ve güvenli fabrika fonksiyonları."""

from __future__ import annotations

import json
import re
from typing import Any

import requests

from src.core.config import AppConfig
from src.core.exceptions import AIProviderError
from src.core.security import mask_sensitive_value
from src.interfaces.ai_provider import (
    BaseEmbeddingProvider,
    BaseLLMProvider,
    NullEmbeddingProvider,
    NullLLMProvider,
)

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

_DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"
_DEFAULT_OPENAI_LLM_MODEL = "gpt-4o-mini"
_DEFAULT_OPENAI_EMBED_MODEL = "text-embedding-3-small"
_DEFAULT_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
_DEFAULT_GEMINI_LLM_MODEL = "gemini-3.5-flash-lite"
_DEFAULT_GEMINI_EMBED_MODEL = "gemini-embedding-2"
_DEFAULT_OLLAMA_BASE = "http://localhost:11434"


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Model yanıtından (markdown kod bloğu olsa bile) JSON nesnesini güvenli çıkarır."""
    cleaned = raw_text.strip()
    fence_match = _JSON_FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise AIProviderError("LLM yanıtı geçerli JSON nesnesi içermiyor.")
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise AIProviderError("LLM yanıtındaki JSON ayrıştırılamadı.") from exc

    if not isinstance(parsed, dict):
        raise AIProviderError("LLM JSON yanıtı bir nesne (dict) olmalıdır.")
    return parsed


def _safe_error_message(provider: str, exc: Exception, secret: str = "") -> str:
    message = str(exc)
    if secret:
        message = message.replace(secret, mask_sensitive_value(secret))
    return f"{provider} isteği başarısız oldu: {message}"


def _post_json(
    url: str,
    *,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    provider_name: str,
    secret: str = "",
) -> dict[str, Any]:
    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers or {},
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        raise AIProviderError(_safe_error_message(provider_name, exc, secret)) from exc
    except ValueError as exc:
        raise AIProviderError(f"{provider_name} geçerli JSON yanıtı döndürmedi.") from exc
    if not isinstance(data, dict):
        raise AIProviderError(f"{provider_name} beklenmeyen yanıt biçimi döndürdü.")
    return data


class OpenAILLMProvider(BaseLLMProvider):
    """OpenAI ve OpenAI-uyumlu (`custom`) chat completion sağlayıcısı."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = _DEFAULT_OPENAI_LLM_MODEL,
        base_url: str = _DEFAULT_OPENAI_BASE,
        timeout_seconds: int = 30,
        provider_name: str = "openai",
    ) -> None:
        self.provider_name = provider_name
        self._api_key = api_key
        self._model = model or _DEFAULT_OPENAI_LLM_MODEL
        self._base_url = (base_url or _DEFAULT_OPENAI_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._api_key and self._model and self._base_url)

    def analyze_text(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_available:
            raise AIProviderError(f"{self.provider_name} LLM sağlayıcısı hazır değil.")
        data = _post_json(
            f"{self._base_url}/chat/completions",
            payload={
                "model": self._model,
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            timeout=self._timeout,
            provider_name=self.provider_name,
            secret=self._api_key,
        )
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(f"{self.provider_name} yanıtından metin okunamadı.") from exc
        if not isinstance(content, str):
            raise AIProviderError(f"{self.provider_name} metin olmayan yanıt döndürdü.")
        return content

    def analyze_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return extract_json_object(self.analyze_text(system_prompt, user_prompt))


class GeminiLLMProvider(BaseLLMProvider):
    """Google Gemini REST API (`generateContent`) sağlayıcısı."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = _DEFAULT_GEMINI_LLM_MODEL,
        base_url: str = _DEFAULT_GEMINI_BASE,
        timeout_seconds: int = 30,
    ) -> None:
        self._api_key = api_key
        self._model = model or _DEFAULT_GEMINI_LLM_MODEL
        self._base_url = (base_url or _DEFAULT_GEMINI_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._api_key and self._model)

    def analyze_text(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_available:
            raise AIProviderError("Gemini LLM sağlayıcısı hazır değil.")
        model_name = self._model.removeprefix("models/")
        url = f"{self._base_url}/models/{model_name}:generateContent"
        data = _post_json(
            url,
            payload={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            },
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
            timeout=self._timeout,
            provider_name=self.provider_name,
            secret=self._api_key,
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("Gemini yanıtından metin okunamadı.") from exc
        if not text:
            raise AIProviderError("Gemini boş yanıt döndürdü.")
        return text

    def analyze_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return extract_json_object(self.analyze_text(system_prompt, user_prompt))


class OllamaLLMProvider(BaseLLMProvider):
    """Yerel Ollama `/api/chat` sağlayıcısı (API anahtarı gerektirmez)."""

    provider_name = "ollama"

    def __init__(
        self,
        *,
        model: str,
        base_url: str = _DEFAULT_OLLAMA_BASE,
        timeout_seconds: int = 60,
    ) -> None:
        self._model = model
        self._base_url = (base_url or _DEFAULT_OLLAMA_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._model and self._base_url)

    def analyze_text(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_available:
            raise AIProviderError("Ollama LLM sağlayıcısı hazır değil.")
        data = _post_json(
            f"{self._base_url}/api/chat",
            payload={
                "model": self._model,
                "stream": False,
                "options": {"temperature": 0.0},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=self._timeout,
            provider_name=self.provider_name,
        )
        try:
            content = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise AIProviderError("Ollama yanıtından metin okunamadı.") from exc
        if not isinstance(content, str):
            raise AIProviderError("Ollama metin olmayan yanıt döndürdü.")
        return content

    def analyze_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return extract_json_object(self.analyze_text(system_prompt, user_prompt))


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    """OpenAI ve OpenAI-uyumlu `/embeddings` sağlayıcısı."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = _DEFAULT_OPENAI_EMBED_MODEL,
        base_url: str = _DEFAULT_OPENAI_BASE,
        timeout_seconds: int = 30,
        provider_name: str = "openai",
    ) -> None:
        self.provider_name = provider_name
        self._api_key = api_key
        self._model = model or _DEFAULT_OPENAI_EMBED_MODEL
        self._base_url = (base_url or _DEFAULT_OPENAI_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._api_key and self._model and self._base_url)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.is_available:
            raise AIProviderError(f"{self.provider_name} embedding sağlayıcısı hazır değil.")
        data = _post_json(
            f"{self._base_url}/embeddings",
            payload={"model": self._model, "input": texts},
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            timeout=self._timeout,
            provider_name=self.provider_name,
            secret=self._api_key,
        )
        try:
            items = sorted(data["data"], key=lambda row: int(row.get("index", 0)))
            vectors = [[float(v) for v in item["embedding"]] for item in items]
        except (KeyError, TypeError, ValueError) as exc:
            raise AIProviderError(f"{self.provider_name} embedding yanıtı okunamadı.") from exc
        if len(vectors) != len(texts):
            raise AIProviderError(f"{self.provider_name} eksik embedding vektörü döndürdü.")
        return vectors


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    """Google Gemini `batchEmbedContents` embedding sağlayıcısı."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = _DEFAULT_GEMINI_EMBED_MODEL,
        base_url: str = _DEFAULT_GEMINI_BASE,
        timeout_seconds: int = 30,
    ) -> None:
        self._api_key = api_key
        self._model = model or _DEFAULT_GEMINI_EMBED_MODEL
        self._base_url = (base_url or _DEFAULT_GEMINI_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._api_key and self._model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.is_available:
            raise AIProviderError("Gemini embedding sağlayıcısı hazır değil.")
        model_path = self._model if self._model.startswith("models/") else f"models/{self._model}"
        url = f"{self._base_url}/{model_path}:batchEmbedContents"
        all_vectors: list[list[float]] = []
        # Gemini batchEmbedContents tek istekte en fazla 100 metin kabul eder.
        for start in range(0, len(texts), 100):
            chunk = texts[start : start + 100]
            requests_payload = [
                {"model": model_path, "content": {"parts": [{"text": t}]}} for t in chunk
            ]
            data = _post_json(
                url,
                payload={"requests": requests_payload},
                headers={
                    "x-goog-api-key": self._api_key,
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
                provider_name=self.provider_name,
                secret=self._api_key,
            )
            try:
                vectors = [[float(v) for v in item["values"]] for item in data["embeddings"]]
            except (KeyError, TypeError, ValueError) as exc:
                raise AIProviderError("Gemini embedding yanıtı okunamadı.") from exc
            if len(vectors) != len(chunk):
                raise AIProviderError("Gemini eksik embedding vektörü döndürdü.")
            all_vectors.extend(vectors)
        return all_vectors


class OllamaEmbeddingProvider(BaseEmbeddingProvider):
    """Yerel Ollama `/api/embed` sağlayıcısı."""

    provider_name = "ollama"

    def __init__(
        self,
        *,
        model: str,
        base_url: str = _DEFAULT_OLLAMA_BASE,
        timeout_seconds: int = 60,
    ) -> None:
        self._model = model
        self._base_url = (base_url or _DEFAULT_OLLAMA_BASE).rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_available(self) -> bool:
        return bool(self._model and self._base_url)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.is_available:
            raise AIProviderError("Ollama embedding sağlayıcısı hazır değil.")
        data = _post_json(
            f"{self._base_url}/api/embed",
            payload={"model": self._model, "input": texts},
            timeout=self._timeout,
            provider_name=self.provider_name,
        )
        try:
            vectors = [[float(v) for v in row] for row in data["embeddings"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise AIProviderError("Ollama embedding yanıtı okunamadı.") from exc
        if len(vectors) != len(texts):
            raise AIProviderError("Ollama eksik embedding vektörü döndürdü.")
        return vectors


def build_llm_provider(config: AppConfig) -> BaseLLMProvider:
    """Yapılandırmaya göre LLM sağlayıcısını oluşturur; eksikse çevrimdışı fallback döner."""
    provider = config.llm_provider.lower()
    if provider == "none":
        return NullLLMProvider()
    if provider == "ollama":
        if not config.llm_model:
            return NullLLMProvider()
        return OllamaLLMProvider(
            model=config.llm_model,
            base_url=config.llm_base_url or _DEFAULT_OLLAMA_BASE,
            timeout_seconds=config.llm_timeout_seconds,
        )
    if not config.llm_api_key:
        return NullLLMProvider()
    if provider == "gemini":
        return GeminiLLMProvider(
            api_key=config.llm_api_key,
            model=config.llm_model or _DEFAULT_GEMINI_LLM_MODEL,
            base_url=config.llm_base_url or _DEFAULT_GEMINI_BASE,
            timeout_seconds=config.llm_timeout_seconds,
        )
    if provider in {"openai", "custom"}:
        if provider == "custom" and not config.llm_base_url:
            return NullLLMProvider()
        return OpenAILLMProvider(
            api_key=config.llm_api_key,
            model=config.llm_model or _DEFAULT_OPENAI_LLM_MODEL,
            base_url=config.llm_base_url or _DEFAULT_OPENAI_BASE,
            timeout_seconds=config.llm_timeout_seconds,
            provider_name=provider,
        )
    return NullLLMProvider()


def build_embedding_provider(config: AppConfig) -> BaseEmbeddingProvider:
    """Yapılandırmaya göre embedding sağlayıcısını oluşturur; eksikse fallback döner."""
    provider = config.embedding_provider.lower()
    if provider == "none":
        return NullEmbeddingProvider()
    if provider == "ollama":
        if not config.embedding_model:
            return NullEmbeddingProvider()
        return OllamaEmbeddingProvider(
            model=config.embedding_model,
            base_url=config.llm_base_url or _DEFAULT_OLLAMA_BASE,
            timeout_seconds=config.llm_timeout_seconds,
        )
    if not config.llm_api_key:
        return NullEmbeddingProvider()
    if provider == "gemini":
        return GeminiEmbeddingProvider(
            api_key=config.llm_api_key,
            model=config.embedding_model or _DEFAULT_GEMINI_EMBED_MODEL,
            base_url=config.llm_base_url or _DEFAULT_GEMINI_BASE,
            timeout_seconds=config.llm_timeout_seconds,
        )
    if provider in {"openai", "custom"}:
        if provider == "custom" and not config.llm_base_url:
            return NullEmbeddingProvider()
        return OpenAIEmbeddingProvider(
            api_key=config.llm_api_key,
            model=config.embedding_model or _DEFAULT_OPENAI_EMBED_MODEL,
            base_url=config.llm_base_url or _DEFAULT_OPENAI_BASE,
            timeout_seconds=config.llm_timeout_seconds,
            provider_name=provider,
        )
    return NullEmbeddingProvider()
