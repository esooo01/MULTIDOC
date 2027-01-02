from types import SimpleNamespace

import requests

from src.ai import web_search

CONFIG = SimpleNamespace(llm_provider="gemini", llm_api_key="k", llm_model="")


def test_sources_are_returned(monkeypatch):
    body = {"candidates": [{"content": {"parts": [{"text": "cevap"}]}, "groundingMetadata": {
        "groundingChunks": [{"web": {"title": "resmi", "uri": "https://example.org"}}]}}]}
    reply = SimpleNamespace(raise_for_status=lambda: None, json=lambda: body)
    monkeypatch.setattr(web_search.requests, "post", lambda *a, **k: reply)
    assert web_search.web_answer(CONFIG, "soru")[1] == [("resmi", "https://example.org")]


def test_unavailable_search_returns_none(monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError()

    monkeypatch.setattr(web_search.requests, "post", fail)
    assert web_search.web_answer(CONFIG, "soru") is None


def test_every_page_is_in_menu_once():
    from src.ui.constants import NAV_ITEMS
    from src.ui.sidebar import _MENU

    keys = [key for _, group in _MENU for key in group]
    assert sorted(keys) == sorted(item.key for item in NAV_ITEMS)
