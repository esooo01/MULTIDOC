"""Türkçe harflere duyarsız arama için metin sadeleştirme."""


def search_key(text: str) -> str:
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").casefold()
