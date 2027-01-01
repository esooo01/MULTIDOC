from pathlib import Path

from src.legal.source_catalog import OfficialSource
from src.legal.source_monitor import (
    FetchResponse,
    check_official_sources,
    parse_mevzuat_counts,
    source_status,
)


def test_parse_official_mevzuat_counts():
    html = b"""
    <html><body><table>
    <tr><td>Kanun*</td><td>918*</td></tr>
    <tr><td>Cumhurba\xc5\x9fkanl\xc4\xb1\xc4\x9f\xc4\xb1 Kararnameleri</td><td>33</td></tr>
    <tr><td>Y\xc3\xb6netmelikler</td><td>9.039</td></tr>
    <tr><td>Tebli\xc4\x9fler</td><td>4.523</td></tr>
    <tr><td>TOPLAM</td><td>19.302</td></tr>
    </table></body></html>
    """
    counts = parse_mevzuat_counts(html)
    assert counts["kanun"] == 918
    assert counts["yonetmelik"] == 9039
    assert counts["teblig"] == 4523
    assert counts["toplam"] == 19302


def test_first_check_is_new_and_persisted(tmp_path: Path):
    source = OfficialSource("test", "Test kaynağı", "https://example.gov.tr/", "test", "daily", "fixture")

    def fake_fetcher(url, headers, timeout):
        assert headers["User-Agent"].startswith("MULTIDOC-AI")
        return FetchResponse(200, b"official text", '"etag-1"', "Wed, 01 Jan 2027 00:00:00 GMT", url)

    db = tmp_path / "data" / "mevzuat.db"
    results = check_official_sources(db, sources=[source], fetcher=fake_fetcher, checked_at="2027-01-01T00:00:00+00:00")
    assert results[0].status == "new"
    assert results[0].http_status == 200
    assert source_status(db)[0]["last_result"] == "new"


def test_identical_content_is_unchanged(tmp_path: Path):
    source = OfficialSource("test", "Test kaynağı", "https://example.gov.tr/", "test", "daily", "fixture")
    db = tmp_path / "mevzuat.db"

    def fake_fetcher(url, headers, timeout):
        return FetchResponse(200, b"same body", '"etag-1"', None, url)

    check_official_sources(db, sources=[source], fetcher=fake_fetcher, checked_at="t1")
    result = check_official_sources(db, sources=[source], fetcher=fake_fetcher, checked_at="t2")
    assert result[0].status == "unchanged"


def test_changed_content_is_reported(tmp_path: Path):
    source = OfficialSource("test", "Test kaynağı", "https://example.gov.tr/", "test", "daily", "fixture")
    db = tmp_path / "mevzuat.db"
    bodies = [b"first", b"second"]

    def first_fetch(url, headers, timeout):
        return FetchResponse(200, bodies.pop(0), None, None, url)

    check_official_sources(db, sources=[source], fetcher=first_fetch, checked_at="t1")
    result = check_official_sources(db, sources=[source], fetcher=first_fetch, checked_at="t2")
    assert result[0].status == "changed"


def test_non_200_is_not_treated_as_success(tmp_path: Path):
    source = OfficialSource("test", "Test kaynağı", "https://example.gov.tr/", "test", "daily", "fixture")
    db = tmp_path / "mevzuat.db"

    def fake_fetcher(url, headers, timeout):
        return FetchResponse(503, b"", None, None, url)

    result = check_official_sources(db, sources=[source], fetcher=fake_fetcher, checked_at="t1")
    assert result[0].status == "unavailable"
    assert result[0].http_status == 503


def test_cross_domain_redirect_is_rejected(tmp_path: Path):
    source = OfficialSource("test", "Test kaynağı", "https://example.gov.tr/", "test", "daily", "fixture")
    db = tmp_path / "mevzuat.db"

    def fake_fetcher(url, headers, timeout):
        return FetchResponse(200, b"body", None, None, "https://untrusted.example/redirect")

    result = check_official_sources(db, sources=[source], fetcher=fake_fetcher, checked_at="t1")
    assert result[0].status == "rejected_redirect"
