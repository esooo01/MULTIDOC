"""Onaylanmış ve tarihi uygun mevzuat sürümlerinin denetimli araması.

Bu modül, legislation_ingest.py tarafından oluşturulan tabloları kullanır.
Yalnızca editör tarafından onaylanmış sürümler aramaya alınır.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REVIEW_DECISIONS = {"approved", "rejected"}


def _tables_exist(conn: sqlite3.Connection) -> bool:
    expected = {"legislation_documents", "legislation_versions", "legislation_articles", "legislation_articles_fts"}
    found = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")
    }
    return expected.issubset(found)


def _iso_date(value: str | date | None) -> str:
    if value is None:
        return date.today().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError as exc:
        raise ValueError("Tarih YYYY-AA-GG biçiminde olmalıdır.") from exc


def _initialize_review_history(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS legislation_review_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version_id INTEGER NOT NULL,
            previous_status TEXT NOT NULL,
            new_status TEXT NOT NULL CHECK(new_status IN ('approved','rejected')),
            reviewer TEXT NOT NULL,
            review_note TEXT NOT NULL,
            reviewed_at TEXT NOT NULL
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_legislation_review_history_version "
        "ON legislation_review_history(version_id, reviewed_at)"
    )


def list_pending_review(db_path: Path) -> list[dict[str, Any]]:
    """İnceleme bekleyen sürümleri ve madde sayılarını listeler."""
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if not _tables_exist(conn):
            return []
        rows = conn.execute(
            """SELECT v.id AS version_id, v.document_key, d.title, d.document_type,
                      d.official_number, d.publisher, v.source_url, v.version_sha256,
                      v.publication_date, v.effective_date, v.repeal_date,
                      v.retrieved_at, COUNT(a.id) AS article_count
               FROM legislation_versions v
               JOIN legislation_documents d ON d.document_key=v.document_key
               LEFT JOIN legislation_articles a ON a.version_id=v.id
               WHERE v.review_status='pending_review'
               GROUP BY v.id ORDER BY v.retrieved_at DESC, v.id DESC"""
        ).fetchall()
    return [dict(row) for row in rows]


def review_legislation_version(
    db_path: Path,
    version_id: int,
    decision: str,
    *,
    reviewer: str,
    note: str,
    reviewed_at: str | None = None,
) -> None:
    """Tek bir pending_review sürümünü gerekçeli olarak onaylar veya reddeder.

    Bu fonksiyon yönetici/incelemeci tarafından çalıştırılmak içindir. Uygulama
    kullanıcılarına genel erişimli bir onay düğmesi olarak sunulmamalıdır.
    """
    if decision not in REVIEW_DECISIONS:
        raise ValueError("decision 'approved' veya 'rejected' olmalıdır.")
    if not reviewer.strip():
        raise ValueError("İncelemeci adı boş bırakılamaz.")
    if not note.strip():
        raise ValueError("İnceleme gerekçesi boş bırakılamaz.")
    timestamp = reviewed_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if not _tables_exist(conn):
            raise RuntimeError("Mevzuat içe aktarma tabloları bulunamadı.")
        _initialize_review_history(conn)
        row = conn.execute(
            """SELECT v.*, d.publisher, COUNT(a.id) AS article_count
               FROM legislation_versions v
               JOIN legislation_documents d ON d.document_key=v.document_key
               LEFT JOIN legislation_articles a ON a.version_id=v.id
               WHERE v.id=? GROUP BY v.id""",
            (version_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"Mevzuat sürümü bulunamadı: {version_id}")
        if row["review_status"] != "pending_review":
            raise ValueError("Yalnızca pending_review durumundaki sürümler incelenebilir.")
        if not str(row["full_text"]).strip() or int(row["article_count"]) < 1:
            raise ValueError("Metin veya madde kayıtları eksik; bu sürüm onaylanamaz.")
        parsed = urlparse(str(row["source_url"]))
        if parsed.scheme != "https" or not parsed.netloc or not str(row["publisher"]).strip():
            raise ValueError("HTTPS kaynak adresi ve yayıncı bilgisi doğrulanmalıdır.")
        for field in ("publication_date", "effective_date", "repeal_date"):
            value = row[field]
            if value:
                _iso_date(str(value))
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            "UPDATE legislation_versions SET review_status=? WHERE id=? AND review_status='pending_review'",
            (decision, version_id),
        )
        if cursor.rowcount != 1:
            raise RuntimeError("Sürüm eşzamanlı olarak değiştirilmiş; yeniden listeleyin.")
        conn.execute(
            """INSERT INTO legislation_review_history
               (version_id,previous_status,new_status,reviewer,review_note,reviewed_at)
               VALUES(?,?,?,?,?,?)""",
            (version_id, "pending_review", decision, reviewer.strip(), note.strip(), timestamp),
        )


def _fts_query(query: str) -> str:
    stop_words = {
        "nedir", "nasıl", "için", "ile", "veya", "midir", "mıdır", "kadar",
        "olan", "olur", "hangi", "zaman", "gibi", "daha", "bir", "kaç",
        "var", "mi", "mı", "mu", "mü", "en", "ne", "bu", "şu", "da", "de",
    }
    terms = list(dict.fromkeys(
        token.casefold()
        for token in re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", query)
        if len(token) > 1 and token.casefold() not in stop_words
    ))
    if not terms:
        return ""
    return " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)


def search_approved_legislation(
    db_path: Path,
    query: str,
    *,
    limit: int = 8,
    as_of: str | date | None = None,
) -> list[dict[str, Any]]:
    """Yalnızca onaylı, yürürlük tarihi uygun ve belge başına en güncel sürümü arar."""
    if not query or not query.strip():
        return []
    if limit < 1 or limit > 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır.")
    match = _fts_query(query)
    if not match or not db_path.exists():
        return []
    today = _iso_date(as_of)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if not _tables_exist(conn):
            return []
        rows = conn.execute(
            """WITH eligible AS (
                   SELECT v.*
                   FROM legislation_versions v
                   WHERE v.review_status='approved'
                     AND (v.effective_date IS NULL OR date(v.effective_date) <= date(?))
                     AND (v.repeal_date IS NULL OR date(v.repeal_date) >= date(?))
                     AND NOT EXISTS (
                         SELECT 1 FROM legislation_versions newer
                         WHERE newer.document_key=v.document_key
                           AND newer.review_status='approved'
                           AND (newer.effective_date IS NULL OR date(newer.effective_date) <= date(?))
                           AND (newer.repeal_date IS NULL OR date(newer.repeal_date) >= date(?))
                           AND (
                               COALESCE(newer.effective_date,'') > COALESCE(v.effective_date,'')
                               OR (COALESCE(newer.effective_date,'') = COALESCE(v.effective_date,'')
                                   AND (newer.retrieved_at > v.retrieved_at
                                        OR (newer.retrieved_at=v.retrieved_at AND newer.id>v.id)))
                           )
                     )
               )
               SELECT d.document_key, d.document_type, d.title, d.official_number,
                      d.publisher, v.id AS version_id, v.version_sha256,
                      v.source_url, v.publication_date, v.effective_date, v.repeal_date,
                      v.retrieved_at, f.article_no, a.article_text,
                      bm25(legislation_articles_fts) AS relevance
               FROM legislation_articles_fts f
               JOIN eligible v ON v.id=CAST(f.version_id AS INTEGER)
               JOIN legislation_documents d ON d.document_key=v.document_key
               JOIN legislation_articles a
                 ON a.version_id=v.id AND a.article_no=f.article_no
               WHERE legislation_articles_fts MATCH ?
               ORDER BY relevance LIMIT ?""",
            (today, today, today, today, match, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def format_search_result(row: dict[str, Any]) -> tuple[str, str, str]:
    """Mevcut Streamlit/verifier üçlü kaynak biçimine dönüştürür."""
    official_number = str(row.get("official_number") or "").strip()
    # Sayılı kanun/CBK numaraları, mevcut atıf denetleyicisiyle uyumludur.
    source_label = official_number if re.fullmatch(r"\d{4,6}", official_number) else str(row["title"])
    metadata = [
        f"Resmî kaynak: {row['source_url']}",
        f"Yayıncı: {row['publisher']}",
        f"Sürüm özeti (SHA-256): {row['version_sha256']}",
        f"Alınma tarihi: {row['retrieved_at']}",
    ]
    if row.get("effective_date"):
        metadata.append(f"Yürürlük tarihi: {row['effective_date']}")
    if row.get("repeal_date"):
        metadata.append(f"Yürürlük sonu: {row['repeal_date']}")
    source_note = "\n".join(metadata)
    article_text = f"{source_note}\n\n{row['article_text']}"
    return source_label, str(row["article_no"]), article_text
