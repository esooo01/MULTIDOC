from pathlib import Path

import pytest

from src.legal.legislation_ingest import import_manifest_entry
from src.legal.approved_legislation import (
    list_pending_review,
    review_legislation_version,
    search_approved_legislation,
)


def _import_sample(tmp_path: Path, *, effective_date=None, repeal_date=None):
    source = tmp_path / "sample.txt"
    source.write_text(
        "TEST MEVZUATI\nMADDE 1 - Deneme süresi iki ayı aşamaz.\n"
        "MADDE 2 - İzin hakkı ilgili koşullara göre kullanılır.\n",
        encoding="utf-8",
    )
    entry = {
        "document_key": "test-kanun-001",
        "document_type": "kanun",
        "title": "Test Kanunu",
        "official_number": "99991",
        "publisher": "Test Resmî Kurumu",
        "source_url": "https://example.gov.tr/test-kanunu",
        "local_path": "sample.txt",
        "effective_date": effective_date,
        "repeal_date": repeal_date,
    }
    db = tmp_path / "data" / "mevzuat.db"
    result = import_manifest_entry(tmp_path, db, entry, retrieved_at="2027-01-01T00:00:00+00:00")
    return db, result


def test_pending_version_is_not_searchable(tmp_path):
    db, result = _import_sample(tmp_path)
    assert result.status == "pending_review"
    assert len(list_pending_review(db)) == 1
    assert search_approved_legislation(db, "deneme süresi") == []


def test_approved_version_is_searchable_with_source_metadata(tmp_path):
    db, result = _import_sample(tmp_path)
    review_legislation_version(
        db, 1, "approved", reviewer="test-incelemeci", note="Resmî kaynak doğrulandı"
    )
    rows = search_approved_legislation(db, "deneme süresi", as_of="2027-01-02")
    assert len(rows) == 1
    assert rows[0]["title"] == "Test Kanunu"
    assert rows[0]["source_url"] == "https://example.gov.tr/test-kanunu"
    assert rows[0]["article_no"] == "MADDE 1"


def test_rejected_version_is_not_searchable(tmp_path):
    db, _ = _import_sample(tmp_path)
    review_legislation_version(
        db, 1, "rejected", reviewer="test-incelemeci", note="Belge doğrulanamadı"
    )
    assert search_approved_legislation(db, "deneme süresi") == []


def test_review_requires_reviewer_and_reason(tmp_path):
    db, _ = _import_sample(tmp_path)
    with pytest.raises(ValueError):
        review_legislation_version(db, 1, "approved", reviewer=" ", note="kontrol")
    with pytest.raises(ValueError):
        review_legislation_version(db, 1, "approved", reviewer="incelemeci", note=" ")


def test_cannot_review_same_version_twice(tmp_path):
    db, _ = _import_sample(tmp_path)
    review_legislation_version(
        db, 1, "approved", reviewer="incelemeci", note="Kontrol edildi"
    )
    with pytest.raises(ValueError):
        review_legislation_version(
            db, 1, "rejected", reviewer="incelemeci", note="Tekrar karar"
        )


def test_future_effective_version_is_not_searchable(tmp_path):
    db, _ = _import_sample(tmp_path, effective_date="2027-02-01")
    review_legislation_version(
        db, 1, "approved", reviewer="incelemeci", note="Yayımlandı, ileri tarihte yürürlük"
    )
    assert search_approved_legislation(db, "deneme süresi", as_of="2027-01-15") == []
    assert len(search_approved_legislation(db, "deneme süresi", as_of="2027-02-01")) == 1


def test_repealed_version_is_not_searchable_after_repeal_date(tmp_path):
    db, _ = _import_sample(tmp_path, repeal_date="2027-01-10")
    review_legislation_version(
        db, 1, "approved", reviewer="incelemeci", note="Tarihleri kontrol edildi"
    )
    assert search_approved_legislation(db, "deneme süresi", as_of="2027-01-09")
    assert search_approved_legislation(db, "deneme süresi", as_of="2027-01-11") == []
