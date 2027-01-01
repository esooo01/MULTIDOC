"""Resmî kaynaktan edinilmiş mevzuat dosyalarını sürüm kontrollü olarak içe aktarır.

Bu modül internetten otomatik indirme yapmaz. Yalnızca yerel dosyaları işler;
her sürümü kaynak iziyle kaydeder ve ilk aşamada `pending_review` durumunda tutar.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = {".pdf", ".html", ".htm", ".txt", ".docx"}
ARTICLE_PATTERN = re.compile(
    r"(?im)^\s*((?:(?:EK|GEÇİCİ|GECICI)\s+)?MADDE\s+"
    r"[0-9]+(?:\s*/\s*[A-ZÇĞİÖŞÜ])?)\s*(?:[-–—.:])?"
)


@dataclass(frozen=True)
class IngestResult:
    document_key: str
    title: str
    version_sha256: str
    article_count: int
    status: str
    already_present: bool = False


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            value = " ".join(data.split())
            if value:
                self.parts.append(value)


def _normalize_text(value: str) -> str:
    value = value.replace("\u00ad", "")
    value = value.replace("\xa0", " ")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n[ \t]+", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            import pymupdf
        except ImportError as exc:  # pragma: no cover - dependency message
            raise RuntimeError("PDF aktarımı için PyMuPDF kurulmalı: pip install PyMuPDF") from exc
        with pymupdf.open(path) as pdf:
            return _normalize_text("\n".join(page.get_text("text") for page in pdf))
    if suffix in {".html", ".htm"}:
        raw = path.read_text(encoding="utf-8", errors="replace")
        parser = _HTMLTextExtractor()
        parser.feed(raw)
        return _normalize_text(html.unescape("\n".join(parser.parts)))
    if suffix == ".txt":
        return _normalize_text(path.read_text(encoding="utf-8-sig", errors="replace"))
    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:  # pragma: no cover - dependency message
            raise RuntimeError("DOCX aktarımı için python-docx kurulmalı: pip install python-docx") from exc
        doc = Document(path)
        blocks = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                blocks.append(" | ".join(cell.text.strip() for cell in row.cells))
        return _normalize_text("\n".join(blocks))
    raise ValueError(f"Desteklenmeyen dosya türü: {suffix or '(uzantısız)'}")


def split_articles(raw_text: str) -> list[tuple[str, str]]:
    """Mevzuat metnini MADDE başlıklarına ayırır; başlık bulamazsa hata üretir."""
    text = _normalize_text(raw_text)
    matches = list(ARTICLE_PATTERN.finditer(text))
    articles: list[tuple[str, str]] = []
    seen: set[str] = set()
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = _normalize_text(text[start:end])
        article_no = re.sub(r"\s+", " ", match.group(1)).strip()
        if len(body) <= len(match.group(0).strip()) + 4:
            continue
        # Aynı madde başlığı belge içinde birden çok görünürse ilk tam metni koru.
        if article_no not in seen:
            articles.append((article_no, body))
            seen.add(article_no)
    if not articles:
        raise ValueError("Belgede MADDE başlıkları bulunamadı; dosya içe aktarılmadı.")
    return articles


def initialize_ingest_schema(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS legislation_documents (
                document_key TEXT PRIMARY KEY,
                document_type TEXT NOT NULL,
                title TEXT NOT NULL,
                official_number TEXT,
                publisher TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS legislation_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_key TEXT NOT NULL REFERENCES legislation_documents(document_key),
                version_sha256 TEXT NOT NULL,
                local_filename TEXT NOT NULL,
                source_url TEXT NOT NULL,
                publication_date TEXT,
                effective_date TEXT,
                repeal_date TEXT,
                retrieved_at TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'pending_review'
                    CHECK(review_status IN ('pending_review','approved','rejected')),
                parser_format TEXT NOT NULL,
                full_text TEXT NOT NULL,
                UNIQUE(document_key, version_sha256)
            );
            CREATE TABLE IF NOT EXISTS legislation_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_id INTEGER NOT NULL REFERENCES legislation_versions(id) ON DELETE CASCADE,
                article_no TEXT NOT NULL,
                article_text TEXT NOT NULL,
                article_sha256 TEXT NOT NULL,
                UNIQUE(version_id, article_no)
            );
            CREATE INDEX IF NOT EXISTS idx_legislation_versions_key
                ON legislation_versions(document_key, retrieved_at);
            CREATE INDEX IF NOT EXISTS idx_legislation_articles_version
                ON legislation_articles(version_id);
            CREATE VIRTUAL TABLE IF NOT EXISTS legislation_articles_fts USING fts5(
                document_key UNINDEXED, version_id UNINDEXED,
                article_no UNINDEXED, article_text
            );
            """
        )


def _validate_manifest_entry(entry: dict[str, Any]) -> None:
    required = ("document_key", "document_type", "title", "publisher", "source_url", "local_path")
    missing = [name for name in required if not str(entry.get(name, "")).strip()]
    if missing:
        raise ValueError("Manifest alanları eksik: " + ", ".join(missing))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{1,119}", str(entry["document_key"])):
        raise ValueError("document_key yalnızca harf, rakam, nokta, alt çizgi, iki nokta ve tire içerebilir.")
    source_url = str(entry["source_url"]).strip()
    if not source_url.startswith("https://"):
        raise ValueError("source_url HTTPS olmalı; kaynağı doğrulanamayan dosya içe aktarılmaz.")


def _resolve_local_path(project_root: Path, relative_path: str) -> Path:
    root = project_root.resolve()
    target = (root / relative_path).resolve()
    if root != target and root not in target.parents:
        raise ValueError("local_path proje klasörünün dışına çıkamaz.")
    if not target.is_file():
        raise FileNotFoundError(f"Manifest dosyası bulunamadı: {relative_path}")
    if target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Desteklenmeyen dosya türü: {target.suffix}")
    return target


def import_manifest_entry(
    project_root: Path,
    db_path: Path,
    entry: dict[str, Any],
    *,
    retrieved_at: str | None = None,
) -> IngestResult:
    _validate_manifest_entry(entry)
    file_path = _resolve_local_path(project_root, str(entry["local_path"]))
    payload = file_path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    text = extract_text(file_path)
    articles = split_articles(text)
    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    initialize_ingest_schema(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        existing = conn.execute(
            "SELECT id FROM legislation_versions WHERE document_key=? AND version_sha256=?",
            (entry["document_key"], digest),
        ).fetchone()
        if existing:
            return IngestResult(
                str(entry["document_key"]), str(entry["title"]), digest,
                len(articles), "already_present", True
            )
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """INSERT INTO legislation_documents
               (document_key,document_type,title,official_number,publisher,created_at)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(document_key) DO UPDATE SET
                 document_type=excluded.document_type,title=excluded.title,
                 official_number=COALESCE(excluded.official_number, legislation_documents.official_number),
                 publisher=excluded.publisher""",
            (
                entry["document_key"], entry["document_type"], entry["title"],
                entry.get("official_number"), entry["publisher"], timestamp,
            ),
        )
        cursor = conn.execute(
            """INSERT INTO legislation_versions
               (document_key,version_sha256,local_filename,source_url,publication_date,
                effective_date,repeal_date,retrieved_at,review_status,parser_format,full_text)
               VALUES(?,?,?,?,?,?,?,?, 'pending_review',?,?)""",
            (
                entry["document_key"], digest, file_path.name, entry["source_url"],
                entry.get("publication_date"), entry.get("effective_date"),
                entry.get("repeal_date"), timestamp, file_path.suffix.lower().lstrip("."), text,
            ),
        )
        version_id = int(cursor.lastrowid)
        for article_no, article_text in articles:
            article_digest = hashlib.sha256(article_text.encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO legislation_articles(version_id,article_no,article_text,article_sha256) VALUES(?,?,?,?)",
                (version_id, article_no, article_text, article_digest),
            )
            conn.execute(
                "INSERT INTO legislation_articles_fts(document_key,version_id,article_no,article_text) VALUES(?,?,?,?)",
                (entry["document_key"], version_id, article_no, article_text),
            )
    return IngestResult(
        str(entry["document_key"]), str(entry["title"]), digest,
        len(articles), "pending_review", False
    )


def import_manifest(project_root: Path, manifest_path: Path, db_path: Path | None = None) -> list[IngestResult]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("documents"), list):
        raise ValueError("Manifest biçimi hatalı: documents adlı bir liste içermelidir.")
    target_db = db_path or (project_root / "data" / "mevzuat.db")
    results: list[IngestResult] = []
    for index, entry in enumerate(manifest["documents"], start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"Manifest documents[{index - 1}] bir nesne olmalıdır.")
        results.append(import_manifest_entry(project_root, target_db, entry))
    return results


def pending_imports(db_path: Path) -> list[dict[str, Any]]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT v.id,v.document_key,d.title,d.document_type,v.version_sha256,
                      v.source_url,v.retrieved_at,v.review_status,COUNT(a.id) AS article_count
               FROM legislation_versions v
               JOIN legislation_documents d ON d.document_key=v.document_key
               LEFT JOIN legislation_articles a ON a.version_id=v.id
               WHERE v.review_status='pending_review'
               GROUP BY v.id ORDER BY v.retrieved_at DESC"""
        ).fetchall()
    return [dict(row) for row in rows]
