"""Onaylı mevzuatı GitHub'a gönderilebilen bir dosyayla canlı siteye taşır.

data/mevzuat.db depoya girmediği için onaylar sitede görünmez. export_published
onaylı kayıtları mevzuat/onayli.json dosyasına yazar; load_published bu dosyayı
sitedeki veri tabanına yükler. Yalnızca 'approved' kayıtlar taşınır.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.legal.legislation_ingest import initialize_ingest_schema

PUBLISHED = Path("mevzuat") / "onayli.json"
_DOC = ("document_key", "document_type", "title", "official_number", "publisher", "created_at")
_VER = ("document_key", "version_sha256", "local_filename", "source_url", "publication_date",
        "effective_date", "repeal_date", "retrieved_at", "review_status", "parser_format", "full_text")


def export_published(project_root: Path, db_path: Path) -> int:
    initialize_ingest_schema(db_path)
    records = []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        for v in conn.execute("SELECT * FROM legislation_versions WHERE review_status='approved' ORDER BY id"):
            doc = conn.execute("SELECT * FROM legislation_documents WHERE document_key=?",
                               (v["document_key"],)).fetchone()
            articles = conn.execute(
                "SELECT article_no, article_text, article_sha256 FROM legislation_articles "
                "WHERE version_id=? ORDER BY id", (v["id"],)).fetchall()
            records.append({"document": {k: doc[k] for k in _DOC},
                            "version": {k: v[k] for k in _VER},
                            "articles": [list(a) for a in articles]})
    (project_root / PUBLISHED).write_text(
        json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(records)


def load_published(project_root: Path, db_path: Path) -> int:
    """Dosyadaki, veri tabanında henüz olmayan sürümleri ekler. Eklenen sayıyı döndürür."""
    source = project_root / PUBLISHED
    if not source.is_file():
        return 0
    records = json.loads(source.read_text(encoding="utf-8"))
    initialize_ingest_schema(db_path)
    added = 0
    with sqlite3.connect(db_path) as conn:
        for record in records:
            version = record["version"]
            if version["review_status"] != "approved":
                continue
            if conn.execute("SELECT 1 FROM legislation_versions WHERE document_key=? AND version_sha256=?",
                            (version["document_key"], version["version_sha256"])).fetchone():
                continue
            conn.execute(f"INSERT OR IGNORE INTO legislation_documents({','.join(_DOC)}) "
                         f"VALUES({','.join('?' * len(_DOC))})", [record["document"][k] for k in _DOC])
            version_id = conn.execute(
                f"INSERT INTO legislation_versions({','.join(_VER)}) VALUES({','.join('?' * len(_VER))})",
                [version[k] for k in _VER]).lastrowid
            for number, text, digest in record["articles"]:
                conn.execute("INSERT INTO legislation_articles(version_id,article_no,article_text,article_sha256) "
                             "VALUES(?,?,?,?)", (version_id, number, text, digest))
                conn.execute("INSERT INTO legislation_articles_fts(document_key,version_id,article_no,article_text) "
                             "VALUES(?,?,?,?)", (version["document_key"], version_id, number, text))
            added += 1
    return added
