"""Gemini'nin Google Araması ile kaynaklı cevap. Sonuçlar kanun metni sayılmaz."""

from __future__ import annotations

import requests

PROMPT = (
    "Türkiye hukuku hakkındaki soruyu internette araştırıp Türkçe, sade ve kısa cevapla. "
    "Resmî kurum sitelerini tercih et. Bilgiyi kanun metni veya hukuki görüş gibi sunma; "
    "emin olmadığın noktayı söyle."
)


def web_answer(config, question: str):
    """(cevap, [(başlık, adres)], arama önerisi HTML'i) döndürür; arama yapılamazsa None."""
    if config.llm_provider.lower() != "gemini" or not config.llm_api_key:
        return None
    # Yeni modellerde arama ücretsiz katmanda kapalı olabildiği için eski model de denenir.
    for model in dict.fromkeys([config.llm_model or "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]):
        try:
            response = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model.removeprefix('models/')}:generateContent",
                json={
                    "system_instruction": {"parts": [{"text": PROMPT}]},
                    "contents": [{"role": "user", "parts": [{"text": question}]}],
                    "tools": [{"google_search": {}}],
                },
                headers={"x-goog-api-key": config.llm_api_key},
                timeout=45,
            )
            response.raise_for_status()
            candidate = response.json()["candidates"][0]
            text = "".join(p.get("text", "") for p in candidate["content"]["parts"])
            meta = candidate.get("groundingMetadata", {})
        except (requests.RequestException, ValueError, KeyError, IndexError):
            continue
        sources = list(dict.fromkeys(
            (c["web"].get("title", "Kaynak"), c["web"]["uri"])
            for c in meta.get("groundingChunks", []) if c.get("web", {}).get("uri")
        ))
        if text and sources:  # kaynak gösteremeyen cevap araştırma sayılmaz
            return text, sources[:5], meta.get("searchEntryPoint", {}).get("renderedContent", "")
    return None
