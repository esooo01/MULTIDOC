import sqlite3

import pytest

from src.legal.corpus import initialize_database, search_articles, split_articles


def test_split_articles_extracts_numbered_articles():
    text = """BİRİNCİ BÖLÜM\nMADDE 1 - Bu Kanunun amacı açıklanmıştır.\nMADDE 2 - Kapsamı düzenler."""
    articles = split_articles("9999", text)
    assert [item.article_no for item in articles] == ["MADDE 1", "MADDE 2"]
    assert "amacı" in articles[0].text


def test_initialize_database_creates_fts5(tmp_path):
    db = tmp_path / "mevzuat.db"
    initialize_database(db)
    with sqlite3.connect(db) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert "laws" in tables
    assert "law_articles" in tables
    assert "law_articles_fts" in tables


def test_search_empty_query_returns_empty(tmp_path):
    db = tmp_path / "mevzuat.db"
    initialize_database(db)
    assert search_articles(db, "   ") == []


def test_search_rejects_invalid_limit(tmp_path):
    db = tmp_path / "mevzuat.db"
    initialize_database(db)
    with pytest.raises(ValueError):
        search_articles(db, "işçi", 101)


def test_fts_search_returns_stored_article(tmp_path):
    db = tmp_path / "mevzuat.db"
    initialize_database(db)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO laws(law_no,title,short_title,source_name,source_sha256,imported_at) "
            "VALUES('9999','Örnek Kanun','9999 sayılı Kanun','ornek.pdf','abc','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO law_articles(law_no,article_no,article_text,content_sha256) "
            "VALUES('9999','MADDE 1','İşçi deneme süresi iki ayı aşamaz.','def')"
        )
        conn.execute(
            "INSERT INTO law_articles_fts(law_no,article_no,article_text) "
            "VALUES('9999','MADDE 1','İşçi deneme süresi iki ayı aşamaz.')"
        )
    results = search_articles(db, "deneme süresi")
    assert len(results) == 1
    assert results[0]["law_no"] == "9999"
    assert results[0]["article_no"] == "MADDE 1"
