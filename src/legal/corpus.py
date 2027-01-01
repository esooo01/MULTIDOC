"""Sürüm bilgili mevzuat korpusu ve SQLite/FTS5 arama altyapısı.

Bu modül yalnızca projede bulunan ve içeriği doğrulanabilen kaynakları içe aktarır.
Mevzuat kapsamının tamamını temsil ettiği iddiasında bulunmaz.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pymupdf

SCHEMA_VERSION = 1
LAW_METADATA = {
    "4857": {"title": "İş Kanunu", "short_title": "4857 sayılı İş Kanunu"},
    "6098": {"title": "Türk Borçlar Kanunu", "short_title": "6098 sayılı Türk Borçlar Kanunu"},
    "6502": {"title": "Tüketicinin Korunması Hakkında Kanun", "short_title": "6502 sayılı Kanun"},
}

# Madde başlıkları PDF metin çıkarımında bazen satır başında, bazen satır sonunda gelir.
ARTICLE_HEADING = re.compile(
    r"(?im)^\s*((?:(?:EK|GEÇİCİ)\s+)?MADDE\s+([0-9]+(?:\s*/\s*[A-Z])?))\s*[-–—.]?\s*"
)

@dataclass(frozen=True)
class Article:
    law_no: str
    article_no: str
    text: str

@dataclass(frozen=True)
class ImportResult:
    law_no: str
    title: str
    article_count: int
    content_sha256: str
    source_path: str
    imported_at: str


def normalize_text(value: str) -> str:
    value = value.replace("\u00ad", "")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def extract_pdf_text(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Mevzuat PDF dosyası bulunamadı: {path}")
    with pymupdf.open(path) as pdf:
        return "\n".join(page.get_text("text") for page in pdf)


def split_articles(law_no: str, raw_text: str) -> list[Article]:
    """Metni madde başlıklarına böler; başlık bulunmazsa sessizce uydurma kayıt üretmez."""
    text = normalize_text(raw_text)
    matches = list(ARTICLE_HEADING.finditer(text))
    fragments: dict[str, list[str]] = {}
    order: list[str] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = normalize_text(text[start:end])
        article_no = re.sub(r"\s+", " ", match.group(1)).strip(" -–—.")
        # PDF içindekiler tablosu ve madde metni aynı başlığı tekrar edebilir.
        if len(body) <= len(match.group(0).strip()) + 5:
            continue
        if article_no not in fragments:
            fragments[article_no] = []
            order.append(article_no)
        fragments[article_no].append(body)
    return [Article(law_no, number, "\n".join(parts)) for number, parts in ((n, fragments[n]) for n in order)]


def initialize_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS corpus_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS laws (
            law_no TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            short_title TEXT NOT NULL,
            source_name TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            imported_at TEXT NOT NULL,
            coverage_status TEXT NOT NULL DEFAULT 'source_imported'
        );
        CREATE TABLE IF NOT EXISTS law_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            law_no TEXT NOT NULL REFERENCES laws(law_no) ON DELETE CASCADE,
            article_no TEXT NOT NULL,
            article_text TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            UNIQUE(law_no, article_no)
        );
        CREATE INDEX IF NOT EXISTS idx_law_articles_law_no ON law_articles(law_no);
        CREATE VIRTUAL TABLE IF NOT EXISTS law_articles_fts USING fts5(
            law_no UNINDEXED, article_no UNINDEXED, article_text
        );
        """)
        conn.execute(
            "INSERT INTO corpus_meta(key,value) VALUES('schema_version',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(SCHEMA_VERSION),)
        )


def import_law_pdf(db_path: Path, pdf_path: Path, law_no: str) -> ImportResult:
    if law_no not in LAW_METADATA:
        raise ValueError(f"Tanımlanmamış kanun numarası: {law_no}")
    raw_text = extract_pdf_text(pdf_path)
    articles = split_articles(law_no, raw_text)
    if not articles:
        raise ValueError(f"PDF içinden madde başlıkları çıkarılamadı: {pdf_path.name}")
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    imported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta = LAW_METADATA[law_no]
    initialize_database(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM law_articles_fts WHERE law_no=?", (law_no,))
        conn.execute("DELETE FROM law_articles WHERE law_no=?", (law_no,))
        conn.execute(
            "INSERT INTO laws(law_no,title,short_title,source_name,source_sha256,imported_at,coverage_status) "
            "VALUES(?,?,?,?,?,?, 'source_imported') "
            "ON CONFLICT(law_no) DO UPDATE SET title=excluded.title,short_title=excluded.short_title,"
            "source_name=excluded.source_name,source_sha256=excluded.source_sha256,"
            "imported_at=excluded.imported_at,coverage_status='source_imported'",
            (law_no, meta["title"], meta["short_title"], pdf_path.name, digest, imported_at),
        )
        for article in articles:
            article_digest = hashlib.sha256(article.text.encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO law_articles(law_no,article_no,article_text,content_sha256) VALUES(?,?,?,?)",
                (law_no, article.article_no, article.text, article_digest),
            )
            conn.execute(
                "INSERT INTO law_articles_fts(law_no,article_no,article_text) VALUES(?,?,?)",
                (law_no, article.article_no, article.text),
            )
    return ImportResult(law_no, meta["title"], len(articles), digest, str(pdf_path), imported_at)


def search_articles(db_path: Path, query: str, limit: int = 10) -> list[dict[str, str]]:
    """FTS5 araması; kullanıcı sorgusundaki FTS operatörlerini güvenli biçimde tırnaklar."""
    if not query or not query.strip():
        return []
    if limit < 1 or limit > 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır")
    stop_words = {
        "nedir", "nasıl", "için", "ile", "veya", "midir", "mıdır", "kadar",
        "olan", "olur", "hangi", "zaman", "gibi", "daha", "ben", "bir", "kaç",
        "var", "mi", "mı", "mu", "mü", "en", "ne", "bu", "şu", "da", "de",
    }
    terms = list(dict.fromkeys(
        term.lower()
        for term in re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", query)
        if len(term) > 1 and term.lower() not in stop_words
    ))
    if not terms:
        return []
    # Doğal dil sorularında her kelimenin madde metninde bulunmasını şart koşmak
    # çoğu zaman sonuç vermediği için OR kullanılır; BM25 en ilgili kayıtları öne alır.
    match_query = " OR ".join(f'"{term.replace(chr(34), chr(34)*2)}"' for term in terms)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT f.law_no,f.article_no,f.article_text,l.title "
            "FROM law_articles_fts f JOIN laws l ON l.law_no=f.law_no "
            "WHERE law_articles_fts MATCH ? "
            "ORDER BY bm25(law_articles_fts) LIMIT ?", (match_query, limit)
        ).fetchall()
    return [dict(row) for row in rows]


def corpus_status(db_path: Path) -> list[dict[str, object]]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT l.law_no,l.title,l.source_name,l.imported_at,l.coverage_status,"
            "COUNT(a.id) AS article_count FROM laws l LEFT JOIN law_articles a "
            "ON a.law_no=l.law_no GROUP BY l.law_no ORDER BY l.law_no"
        ).fetchall()
    return [dict(row) for row in rows]


def import_project_pdfs(project_root: Path, db_path: Path | None = None) -> list[ImportResult]:
    source_dir = project_root / "mevzuat"
    target_db = db_path or project_root / "data" / "mevzuat.db"
    results = []
    for law_no in sorted(LAW_METADATA):
        source = source_dir / f"{law_no}.pdf"
        if source.exists():
            results.append(import_law_pdf(target_db, source, law_no))
    return results
