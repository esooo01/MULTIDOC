from __future__ import annotations

import sqlite3
from pathlib import Path

from src.legal.corpus import initialize_database, search_articles


def _make_test_corpus(db_path: Path) -> None:
    initialize_database(db_path)
    laws = [
        ("4857", "İş Kanunu", "4857 sayılı İş Kanunu", "fixture.pdf", "hash", "2027-01-01"),
        ("6098", "Türk Borçlar Kanunu", "6098 sayılı Türk Borçlar Kanunu", "fixture.pdf", "hash", "2027-01-01"),
        ("6502", "Tüketicinin Korunması Hakkında Kanun", "6502 sayılı Kanun", "fixture.pdf", "hash", "2027-01-01"),
    ]
    articles = [
        (
            "4857", "Madde 15",
            "Madde 15 - İş sözleşmesine deneme kaydı konulduğunda deneme süresi en çok iki ay olabilir. "
            "Toplu iş sözleşmesiyle dört aya kadar uzatılabilir.",
        ),
        (
            "4857", "Madde 53",
            "Madde 53 - Deneme süresi de içinde olmak üzere en az bir yıl çalışan işçilere yıllık ücretli izin verilir.",
        ),
        (
            "4857", "Madde 41",
            "Madde 41 - Fazla çalışma haftalık çalışma süresini aşan çalışmadır.",
        ),
        (
            "4857", "Madde 150",
            "Madde 150 - Deneme süresi veya çalışma süresi hakkında farklı hüküm.",
        ),
        (
            "6098", "MADDE 445",
            "MADDE 445 - Rekabet yasağının süresi özel durum ve koşullar dışında iki yılı aşamaz.",
        ),
        (
            "6098", "MADDE 323",
            "MADDE 323 - Kiracı, işyeri kiralarında devreden kiracı en fazla iki yıl süreyle sorumlu olabilir.",
        ),
        (
            "6502", "MADDE 48",
            "MADDE 48 - Tüketici, mesafeli sözleşmelerde on dört gün içinde cayma hakkını kullanabilir.",
        ),
    ]
    with sqlite3.connect(db_path) as conn:
        conn.executemany(
            "INSERT INTO laws(law_no,title,short_title,source_name,source_sha256,imported_at) "
            "VALUES(?,?,?,?,?,?)", laws
        )
        for law_no, article_no, text in articles:
            conn.execute(
                "INSERT INTO law_articles(law_no,article_no,article_text,content_sha256) VALUES(?,?,?,?)",
                (law_no, article_no, text, "hash"),
            )
            conn.execute(
                "INSERT INTO law_articles_fts(law_no,article_no,article_text) VALUES(?,?,?)",
                (law_no, article_no, text),
            )


def test_maximum_probation_period_returns_only_answering_article(tmp_path: Path) -> None:
    db_path = tmp_path / "mevzuat.db"
    _make_test_corpus(db_path)

    results = search_articles(
        db_path,
        "4857 sayılı İş Kanununa göre deneme süresi en fazla kaç ay olabilir?",
    )

    assert [(row["law_no"], row["article_no"]) for row in results] == [("4857", "Madde 15")]


def test_year_in_question_is_not_mistaken_for_law_number(tmp_path: Path) -> None:
    db_path = tmp_path / "mevzuat.db"
    _make_test_corpus(db_path)

    results = search_articles(
        db_path,
        "2024 yılında 4857 sayılı İş Kanununa göre deneme süresi en fazla kaç ay olabilir?",
    )

    assert [(row["law_no"], row["article_no"]) for row in results] == [("4857", "Madde 15")]


def test_explicit_unknown_law_does_not_fall_back_to_other_laws(tmp_path: Path) -> None:
    db_path = tmp_path / "mevzuat.db"
    _make_test_corpus(db_path)

    assert search_articles(db_path, "9999 sayılı Kanuna göre izin hakkı nedir?") == []
    assert search_articles(db_path, "9999 sayılı Kanunun izin hükümleri nelerdir?") == []


def test_maximum_competition_ban_duration_prioritizes_article_445(tmp_path: Path) -> None:
    db_path = tmp_path / "mevzuat.db"
    _make_test_corpus(db_path)

    results = search_articles(
        db_path,
        "6098 sayılı Türk Borçlar Kanununa göre rekabet yasağı en fazla kaç yıl olabilir?",
    )

    assert results
    assert results[0]["law_no"] == "6098"
    assert results[0]["article_no"] == "MADDE 445"


def test_explicit_article_reference_is_respected(tmp_path: Path) -> None:
    db_path = tmp_path / "mevzuat.db"
    _make_test_corpus(db_path)

    results = search_articles(db_path, "4857 sayılı İş Kanunu Madde 15")

    assert len(results) == 1
    assert results[0]["article_no"] == "Madde 15"
