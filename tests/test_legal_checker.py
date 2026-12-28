"""Hukuki ön tarama testleri (hatalı ve temiz cümleler)."""

from __future__ import annotations

import unittest

from src.legal.checker import article_text, scan

WORK = "Bu sözleşme işveren ile işçi arasındadır. "


def _articles(text: str) -> list[int]:
    return [f.article for f in scan(text)]


class TestLegalChecker(unittest.TestCase):
    def test_flags_risky_sentences(self) -> None:
        cases = {
            "Yüklenici, ağır kusuru olsa dahi zarardan sorumlu tutulamaz.": 115,
            WORK + "İşçi süresinden önce ayrılırsa 50.000 TL cezai şart öder.": 420,
            WORK + "İşçi ayrıldıktan sonra üç (3) yıl rekabet etmeyecektir.": 445,
            WORK + "Deneme süresi 6 ay olarak belirlenmiştir.": 15,
            "Satıcı, tüketici aleyhine fiyatı tek taraflı olarak değiştirebilir.": 5,
            "Tüketicinin cayma hakkı yoktur.": 5,
        }
        for text, article in cases.items():
            with self.subTest(text=text):
                self.assertIn(article, _articles(text))

    def test_clean_sentences_are_not_flagged(self) -> None:
        for text in (
            "Kast ve ağır kusur hali hariç, dolaylı zarardan sorumlu olmayacaktır.",
            WORK + "Taraflardan biri fesheder ise karşılıklı cezai şart uygulanır.",
            WORK + "Deneme süresi 2 ay, rekabet yasağı 1 yıldır.",
            "Deneme süresi 6 ay olan yazılım lisansı verilir.",
            "Tüketicinin 14 gün içinde cayma hakkı vardır.",
        ):
            with self.subTest(text=text):
                self.assertEqual(_articles(text), [])

    def test_article_texts_come_from_law_pdfs(self) -> None:
        self.assertIn("ağır kusurundan", article_text("6098", 115))
        self.assertIn("ceza koşulu geçersizdir", article_text("6098", 420))
        self.assertIn("iki yılı aşamaz", article_text("6098", 445))
        self.assertIn("en çok iki ay", article_text("4857", 15))
        self.assertIn("Haksız şart", article_text("6502", 5))
        self.assertEqual(article_text("6098", 99999), "")


if __name__ == "__main__":
    unittest.main()
