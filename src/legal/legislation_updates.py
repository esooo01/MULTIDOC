"""Mevzuat kaynak kontrollerini takvime bağlar ve manuel inceleme uyarıları üretir.

Bu modül mevzuat metnini otomatik indirmez veya yürürlükteki metni değiştirmez.
Kaynak sayfasındaki değişiklikler yalnızca inceleme uyarısı oluşturur.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable

from src.legal.source_catalog import OFFICIAL_SOURCES, OfficialSource
from src.legal.source_monitor import (
    FetchResponse,
    SourceCheck,
    check_official_sources,
    initialize_source_monitor,
)

# Resmî kaynağın bildirdiği günlük yayın/güncelleme iddiası ayrı, teknik
# kontrol sıklığı ayrı tutulur. On-change sayfalar daha seyrek kontrol edilir.
INTERVALS = {
    "daily_claimed_by_source": timedelta(hours=24),
    "publication_days": timedelta(hours=24),
    "on_change": timedelta(days=7),
    "weekly": timedelta(days=7),
    "monthly": timedelta(days=30),
}
ALERT_STATUSES = {"open", "reviewed_no_legal_change", "update_required", "dismissed"}


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def source_is_due(last_checked_at: str | None, frequency: str, now: datetime) -> bool:
    """Kaynak için kontrol zamanı geldiyse True döndürür."""
    if not last_checked_at:
        return True
    interval = INTERVALS.get(frequency, timedelta(days=7))
    try:
        last = _parse_datetime(last_checked_at)
    except (TypeError, ValueError):
        # Bozuk tarih kontrolü süresiz durdurmasın; kaynağı yeniden kontrol et.
        return True
    return now.astimezone(timezone.utc) - last >= interval


def initialize_update_schema(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    initialize_source_monitor(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS legal_update_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                old_content_sha256 TEXT,
                new_content_sha256 TEXT,
                observed_at TEXT NOT NULL,
                detail TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open'
                    CHECK(status IN ('open','reviewed_no_legal_change','update_required','dismissed')),
                reviewed_at TEXT,
                review_note TEXT,
                UNIQUE(source_id, alert_type, new_content_sha256)
            );
            CREATE INDEX IF NOT EXISTS idx_legal_update_alerts_status
                ON legal_update_alerts(status, observed_at DESC);
            """
        )


def _previous_hash(db_path: Path, source_id: str) -> str | None:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT last_content_sha256 FROM legal_source_state WHERE source_id=?",
            (source_id,),
        ).fetchone()
    return row[0] if row else None


def _record_alerts(db_path: Path, checks: Iterable[SourceCheck]) -> int:
    """Yalnızca değişiklik/erişilememe uyarılarını kaydeder; tekrarları birleştirir."""
    created = 0
    with sqlite3.connect(db_path) as conn:
        for check in checks:
            if check.status == "changed":
                alert_type = "source_content_changed"
                detail = (
                    "Resmî kaynak sayfasının içerik parmak izi değişti. Bu durum tek başına "
                    "bir kanunun değiştiğini kanıtlamaz; Resmî Gazete ve ilgili mevzuat metni incelenmelidir."
                )
            elif check.status == "unavailable":
                alert_type = "source_unavailable"
                detail = check.detail or "Kaynak kontrol edilemedi."
            elif check.status == "rejected_redirect":
                alert_type = "source_redirect_rejected"
                detail = check.detail or "Beklenmeyen alan adına yönlendirme reddedildi."
            else:
                # İlk kayıt (new) başlangıç noktasıdır; değişiklik bildirimi değildir.
                continue

            old_hash = None
            # source_monitor yeni hash'i state tablosuna yazar. Eski hash'i son iki
            # başarılı check kaydından alarak alert'e iliştiriyoruz.
            if alert_type == "source_content_changed":
                with sqlite3.connect(db_path) as read_conn:
                    rows = read_conn.execute(
                        "SELECT content_sha256 FROM legal_source_check_runs "
                        "WHERE source_id=? AND content_sha256 IS NOT NULL "
                        "ORDER BY id DESC LIMIT 2",
                        (check.source_id,),
                    ).fetchall()
                if len(rows) > 1:
                    old_hash = rows[1][0]
            event_key = check.content_sha256
            if event_key is None:
                # Aynı gün tekrarlanan ağ hataları için tek açık uyarı üret.
                event_key = f"{alert_type}:{check.checked_at[:10]}"
            before = conn.total_changes
            conn.execute(
                """INSERT OR IGNORE INTO legal_update_alerts(
                    source_id,source_name,alert_type,old_content_sha256,
                    new_content_sha256,observed_at,detail,status
                ) VALUES(?,?,?,?,?,?,?,'open')""",
                (
                    check.source_id, check.name, alert_type, old_hash,
                    event_key, check.checked_at, detail,
                ),
            )
            if conn.total_changes > before:
                created += 1
        conn.commit()
    return created


def run_scheduled_update_check(
    db_path: Path,
    *,
    sources: Iterable[OfficialSource] = OFFICIAL_SOURCES,
    fetcher: Callable[[str, dict[str, str], int], FetchResponse] | None = None,
    checked_at: str | None = None,
    force: bool = False,
    timeout: int = 15,
) -> dict[str, object]:
    """Vadesi gelen kaynakları kontrol eder ve değişiklik uyarılarını kaydeder."""
    initialize_update_schema(db_path)
    timestamp = checked_at or _utc_now()
    now = _parse_datetime(timestamp)
    source_list = list(sources)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        due: list[OfficialSource] = []
        skipped: list[dict[str, str]] = []
        for source in source_list:
            row = conn.execute(
                "SELECT last_checked_at FROM legal_source_state WHERE source_id=?",
                (source.source_id,),
            ).fetchone()
            last_checked = row["last_checked_at"] if row else None
            if force or source_is_due(last_checked, source.update_frequency, now):
                due.append(source)
            else:
                skipped.append({"source_id": source.source_id, "reason": "kontrol zamanı gelmedi"})

    kwargs = {"sources": due, "checked_at": timestamp, "timeout": timeout}
    if fetcher is not None:
        kwargs["fetcher"] = fetcher
    checks = check_official_sources(db_path, **kwargs)
    alert_count = _record_alerts(db_path, checks)
    return {
        "checked_at": timestamp,
        "checked_count": len(checks),
        "skipped": skipped,
        "alerts_created": alert_count,
        "checks": [
            {
                "source_id": item.source_id,
                "name": item.name,
                "status": item.status,
                "http_status": item.http_status,
                "detail": item.detail,
                "parsed_counts": item.parsed_counts or {},
            }
            for item in checks
        ],
    }


def list_update_alerts(db_path: Path, status: str | None = "open") -> list[dict[str, object]]:
    if not db_path.exists():
        return []
    query = (
        "SELECT id,source_id,source_name,alert_type,old_content_sha256,new_content_sha256,"
        "observed_at,detail,status,reviewed_at,review_note FROM legal_update_alerts"
    )
    params: tuple[object, ...] = ()
    if status is not None:
        if status not in ALERT_STATUSES:
            raise ValueError(f"Geçersiz uyarı durumu: {status}")
        query += " WHERE status=?"
        params = (status,)
    query += " ORDER BY observed_at DESC, id DESC"
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def review_update_alert(
    db_path: Path,
    alert_id: int,
    status: str,
    note: str,
    *,
    reviewed_at: str | None = None,
) -> None:
    if status not in ALERT_STATUSES - {"open"}:
        raise ValueError("İnceleme durumu reviewed_no_legal_change, update_required veya dismissed olmalı.")
    if not note.strip():
        raise ValueError("İnceleme notu boş bırakılamaz.")
    initialize_update_schema(db_path)
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            "UPDATE legal_update_alerts SET status=?,reviewed_at=?,review_note=? WHERE id=?",
            (status, reviewed_at or _utc_now(), note.strip(), alert_id),
        )
        if cursor.rowcount != 1:
            raise KeyError(f"Uyarı bulunamadı: {alert_id}")
