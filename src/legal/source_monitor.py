"""Resmî mevzuat kaynakları için düşük sıklıklı değişiklik/erişilebilirlik izleyicisi.

Bu modül kaynak sayfalarını kontrol eder; mevzuat metnini içe aktarmaz ve
HTML sayfası değişti diye kanun içeriğinin değiştiği sonucunu çıkarmaz.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urlparse

from src.legal.source_catalog import OFFICIAL_SOURCES, OfficialSource

USER_AGENT = "MULTIDOC-AI-LegalSourceMonitor/1.0 (polite periodic source check)"
DEFAULT_TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class FetchResponse:
    status: int
    body: bytes
    etag: str | None = None
    last_modified: str | None = None
    final_url: str | None = None


@dataclass(frozen=True)
class SourceCheck:
    source_id: str
    name: str
    status: str  # new | changed | unchanged | unavailable | rejected_redirect
    http_status: int | None
    content_sha256: str | None
    checked_at: str
    detail: str = ""
    parsed_counts: dict[str, int] | None = None


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.parts.append(text)

    def get_text(self) -> str:
        return " ".join(self.parts)


def _html_to_text(payload: bytes) -> str:
    # Resmî sayfalar UTF-8 kullanır; hatalı karakterlerde güvenli geri dönüş.
    text = payload.decode("utf-8", errors="replace")
    parser = _TextExtractor()
    parser.feed(text)
    return parser.get_text()


def parse_mevzuat_counts(payload: bytes) -> dict[str, int]:
    """MBS hakkımızda sayfasında yayımlanan tür bazlı sayıları yakalar.

    Sayfa tasarımı değişirse boş sözlük döndürür; tahminî sayı üretmez.
    """
    text = _html_to_text(payload)
    patterns = {
        "kanun": r"Kanun\s*\*?\s*([\d.]+)",
        "cumhurbaskanligi_kararnamesi": r"Cumhurbaşkanlığı Kararnameleri\s+([\d.]+)",
        "cumhurbaskanligi_yonetmeligi": r"Cumhurbaşkanlığı Yönetmelikleri\s+([\d.]+)",
        "cumhurbaskani_karari": r"Cumhurbaşkanı Kararları\s+([\d.]+)",
        "cumhurbaskanligi_genelgesi": r"Cumhurbaşkanlığı Genelgeleri\s+([\d.]+)",
        "khk": r"Kanun Hükmünde Kararnameler\s+([\d.]+)",
        "tuzuk": r"Tüzükler\s+([\d.]+)",
        "bakanlar_kurulu_yonetmeligi": r"Bakanlar Kurulu Yönetmelikleri\s+([\d.]+)",
        "yonetmelik": r"Yönetmelikler\s+([\d.]+)",
        "teblig": r"Tebliğler\s+([\d.]+)",
        "toplam": r"TOPLAM\s+([\d.]+)",
    }
    result: dict[str, int] = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            result[key] = int(match.group(1).replace(".", ""))
    return result


def fetch_url(url: str, headers: dict[str, str], timeout: int) -> FetchResponse:
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return FetchResponse(
                status=int(response.status),
                body=response.read(),
                etag=response.headers.get("ETag"),
                last_modified=response.headers.get("Last-Modified"),
                final_url=response.geturl(),
            )
    except urllib.error.HTTPError as exc:
        # HTTP 304 urllib tarafından HTTPError olarak yükseltilebilir.
        if exc.code == 304:
            return FetchResponse(
                status=304,
                body=b"",
                etag=exc.headers.get("ETag"),
                last_modified=exc.headers.get("Last-Modified"),
                final_url=exc.geturl(),
            )
        return FetchResponse(
            status=int(exc.code), body=b"", final_url=exc.geturl()
        )


def initialize_source_monitor(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS legal_source_state (
                source_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                source_type TEXT NOT NULL,
                update_frequency TEXT NOT NULL,
                scope TEXT NOT NULL,
                last_checked_at TEXT,
                last_http_status INTEGER,
                last_result TEXT,
                last_content_sha256 TEXT,
                etag TEXT,
                last_modified TEXT,
                parsed_counts_json TEXT,
                last_error TEXT
            );
            CREATE TABLE IF NOT EXISTS legal_source_check_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                checked_at TEXT NOT NULL,
                http_status INTEGER,
                result TEXT NOT NULL,
                content_sha256 TEXT,
                detail TEXT
            );
            """
        )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check_official_sources(
    db_path: Path,
    *,
    sources: Iterable[OfficialSource] = OFFICIAL_SOURCES,
    fetcher: Callable[[str, dict[str, str], int], FetchResponse] = fetch_url,
    checked_at: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[SourceCheck]:
    """Tanımlı resmî kaynakların HTTP durumunu ve içerik parmak izini kontrol eder."""
    initialize_source_monitor(db_path)
    timestamp = checked_at or _utc_now()
    results: list[SourceCheck] = []

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        for source in sources:
            previous = conn.execute(
                "SELECT * FROM legal_source_state WHERE source_id=?", (source.source_id,)
            ).fetchone()
            headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
            if previous and previous["etag"]:
                headers["If-None-Match"] = previous["etag"]
            if previous and previous["last_modified"]:
                headers["If-Modified-Since"] = previous["last_modified"]

            try:
                response = fetcher(source.url, headers, timeout)
                final_url = response.final_url or source.url
                allowed_host = (urlparse(source.url).hostname or "").lower()
                final_host = (urlparse(final_url).hostname or "").lower()
                if final_host != allowed_host:
                    check = SourceCheck(
                        source.source_id, source.name, "rejected_redirect", response.status,
                        None, timestamp, "Kaynak beklenmeyen farklı bir alan adına yönlendirildi.", None
                    )
                    _save_check(conn, source, check, response, None)
                    results.append(check)
                    continue

                if response.status == 304 and previous:
                    digest = previous["last_content_sha256"]
                    counts = json.loads(previous["parsed_counts_json"] or "{}")
                    check = SourceCheck(
                        source.source_id, source.name, "unchanged", 304, digest,
                        timestamp, "Sunucu koşullu isteğe göre içeriğin değişmediğini bildirdi.", counts
                    )
                elif response.status == 200:
                    digest = hashlib.sha256(response.body).hexdigest()
                    old_digest = previous["last_content_sha256"] if previous else None
                    result = "new" if not previous or not old_digest else ("unchanged" if digest == old_digest else "changed")
                    counts = parse_mevzuat_counts(response.body) if source.source_id == "mevzuat_about" else None
                    check = SourceCheck(
                        source.source_id, source.name, result, 200, digest, timestamp,
                        "Sayfa alındı; içerik parmak izi karşılaştırıldı.", counts
                    )
                else:
                    check = SourceCheck(
                        source.source_id, source.name, "unavailable", response.status,
                        None, timestamp, f"Kaynak HTTP {response.status} yanıtı verdi.", None
                    )
                _save_check(conn, source, check, response, None)
                results.append(check)
            except Exception as exc:  # Ağ hatası tek kaynağın kontrolünü durdurmamalı.
                check = SourceCheck(
                    source.source_id, source.name, "unavailable", None, None,
                    timestamp, f"Kaynak kontrol edilemedi: {type(exc).__name__}: {exc}", None
                )
                _save_check(conn, source, check, None, check.detail)
                results.append(check)
        conn.commit()
    return results


def _save_check(conn: sqlite3.Connection, source: OfficialSource, check: SourceCheck,
                response: FetchResponse | None, error: str | None) -> None:
    etag = response.etag if response else None
    modified = response.last_modified if response else None
    counts_json = json.dumps(check.parsed_counts or {}, ensure_ascii=False)
    conn.execute(
        """INSERT INTO legal_source_state(
            source_id,name,url,source_type,update_frequency,scope,last_checked_at,
            last_http_status,last_result,last_content_sha256,etag,last_modified,
            parsed_counts_json,last_error
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(source_id) DO UPDATE SET
            name=excluded.name,url=excluded.url,source_type=excluded.source_type,
            update_frequency=excluded.update_frequency,scope=excluded.scope,
            last_checked_at=excluded.last_checked_at,last_http_status=excluded.last_http_status,
            last_result=excluded.last_result,
            last_content_sha256=COALESCE(excluded.last_content_sha256,legal_source_state.last_content_sha256),
            etag=COALESCE(excluded.etag,legal_source_state.etag),
            last_modified=COALESCE(excluded.last_modified,legal_source_state.last_modified),
            parsed_counts_json=CASE WHEN excluded.last_result='unavailable' THEN legal_source_state.parsed_counts_json ELSE excluded.parsed_counts_json END,
            last_error=excluded.last_error""",
        (
            source.source_id, source.name, source.url, source.source_type,
            source.update_frequency, source.scope, check.checked_at, check.http_status,
            check.status, check.content_sha256, etag, modified, counts_json, error,
        ),
    )
    conn.execute(
        "INSERT INTO legal_source_check_runs(source_id,checked_at,http_status,result,content_sha256,detail) "
        "VALUES(?,?,?,?,?,?)",
        (source.source_id, check.checked_at, check.http_status, check.status,
         check.content_sha256, check.detail),
    )


def source_status(db_path: Path) -> list[dict[str, object]]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT source_id,name,url,source_type,update_frequency,last_checked_at,"
            "last_http_status,last_result,last_content_sha256,parsed_counts_json,last_error "
            "FROM legal_source_state ORDER BY source_id"
        ).fetchall()
    output = []
    for row in rows:
        item = dict(row)
        try:
            item["parsed_counts"] = json.loads(item.pop("parsed_counts_json") or "{}")
        except json.JSONDecodeError:
            item["parsed_counts"] = {}
            item.pop("parsed_counts_json", None)
        output.append(item)
    return output
