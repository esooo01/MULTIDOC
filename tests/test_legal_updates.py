from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.legal.legislation_updates import (
    list_update_alerts,
    review_update_alert,
    run_scheduled_update_check,
    source_is_due,
)
from src.legal.source_catalog import OfficialSource
from src.legal.source_monitor import FetchResponse


def _source(frequency="daily_claimed_by_source"):
    return OfficialSource(
        source_id="test_source",
        name="Test resmî kaynak",
        url="https://example.gov.tr/mevzuat",
        source_type="official_catalog",
        update_frequency=frequency,
        scope="Yalnızca test kaynağı",
    )


def test_source_is_due_respects_interval():
    now = datetime(2027, 1, 2, tzinfo=timezone.utc)
    assert source_is_due(None, "daily_claimed_by_source", now)
    assert not source_is_due("2027-01-01T12:00:00+00:00", "daily_claimed_by_source", now)
    assert source_is_due("2026-12-31T00:00:00+00:00", "daily_claimed_by_source", now)


def test_first_check_sets_baseline_without_alert(tmp_path: Path):
    db = tmp_path / "data" / "mevzuat.db"
    def fetcher(url, headers, timeout):
        return FetchResponse(200, b"initial page", '"v1"', "Fri, 01 Jan 2027 00:00:00 GMT", url)
    report = run_scheduled_update_check(
        db, sources=[_source()], fetcher=fetcher, checked_at="2027-01-01T00:00:00+00:00"
    )
    assert report["checked_count"] == 1
    assert report["alerts_created"] == 0
    assert list_update_alerts(db) == []


def test_changed_source_creates_manual_review_alert(tmp_path: Path):
    db = tmp_path / "data" / "mevzuat.db"
    def first_fetch(url, headers, timeout):
        return FetchResponse(200, b"initial page", '"v1"', None, url)
    run_scheduled_update_check(
        db, sources=[_source()], fetcher=first_fetch, checked_at="2027-01-01T00:00:00+00:00"
    )
    def second_fetch(url, headers, timeout):
        return FetchResponse(200, b"changed page", '"v2"', None, url)
    report = run_scheduled_update_check(
        db, sources=[_source()], fetcher=second_fetch, checked_at="2027-01-02T01:00:00+00:00"
    )
    alerts = list_update_alerts(db)
    assert report["alerts_created"] == 1
    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "source_content_changed"
    assert "tek başına" in alerts[0]["detail"]


def test_same_change_does_not_duplicate_alert(tmp_path: Path):
    db = tmp_path / "data" / "mevzuat.db"
    def first(url, headers, timeout):
        return FetchResponse(200, b"v1", None, None, url)
    run_scheduled_update_check(db, sources=[_source()], fetcher=first, checked_at="2027-01-01T00:00:00+00:00")
    def second(url, headers, timeout):
        return FetchResponse(200, b"v2", None, None, url)
    run_scheduled_update_check(db, sources=[_source()], fetcher=second, checked_at="2027-01-02T01:00:00+00:00")
    report = run_scheduled_update_check(db, sources=[_source()], fetcher=second, checked_at="2027-01-03T02:00:00+00:00", force=True)
    assert report["alerts_created"] == 0
    assert len(list_update_alerts(db)) == 1


def test_review_requires_note_and_valid_status(tmp_path: Path):
    db = tmp_path / "data" / "mevzuat.db"
    def first(url, headers, timeout):
        return FetchResponse(200, b"v1", None, None, url)
    run_scheduled_update_check(db, sources=[_source()], fetcher=first, checked_at="2027-01-01T00:00:00+00:00")
    def second(url, headers, timeout):
        return FetchResponse(200, b"v2", None, None, url)
    run_scheduled_update_check(db, sources=[_source()], fetcher=second, checked_at="2027-01-02T01:00:00+00:00")
    alert_id = list_update_alerts(db)[0]["id"]
    with pytest.raises(ValueError):
        review_update_alert(db, alert_id, "update_required", "   ")
    review_update_alert(db, alert_id, "reviewed_no_legal_change", "Sayfa tasarımı değişmiş; mevzuat metni aynı.")
    assert list_update_alerts(db) == []
    assert list_update_alerts(db, "reviewed_no_legal_change")[0]["id"] == alert_id


def test_skips_sources_not_yet_due(tmp_path: Path):
    db = tmp_path / "data" / "mevzuat.db"
    def fetcher(url, headers, timeout):
        return FetchResponse(200, b"same", '"v1"', None, url)
    run_scheduled_update_check(db, sources=[_source()], fetcher=fetcher, checked_at="2027-01-01T00:00:00+00:00")
    report = run_scheduled_update_check(db, sources=[_source()], fetcher=fetcher, checked_at="2027-01-01T12:00:00+00:00")
    assert report["checked_count"] == 0
    assert report["skipped"][0]["source_id"] == "test_source"
