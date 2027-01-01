import json
from pathlib import Path

import pytest

from src.legal.legislation_ingest import (
    import_manifest,
    import_manifest_entry,
    pending_imports,
    split_articles,
)


def _entry(relative_path="mevzuat/inbox/ornek.txt"):
    return {
        "document_key": "yonetmelik:ornek-yonetmelik",
        "document_type": "Yönetmelik",
        "title": "Örnek Yönetmelik",
        "official_number": "",
        "publisher": "Resmî kaynak",
        "source_url": "https://www.mevzuat.gov.tr/",
        "publication_date": "2027-01-01",
        "effective_date": "2027-01-01",
        "repeal_date": None,
        "local_path": relative_path,
    }


def test_split_articles_supports_temporary_and_supplementary_articles():
    text = """ÖRNEK DÜZENLEME\nMADDE 1- Amaç ve kapsam.\nMetin devam eder.\nGEÇİCİ MADDE 1- Geçiş hükmü.\nEK MADDE 2- Ek hüküm."""
    articles = split_articles(text)
    assert [number for number, _ in articles] == ["MADDE 1", "GEÇİCİ MADDE 1", "EK MADDE 2"]


def test_import_creates_pending_version_and_articles(tmp_path: Path):
    (tmp_path / "mevzuat" / "inbox").mkdir(parents=True)
    (tmp_path / "mevzuat" / "inbox" / "ornek.txt").write_text(
        "MADDE 1- Amaç. Bu düzenlemenin amacı.\nMADDE 2- Kapsam. Bu düzenlemenin kapsamı.",
        encoding="utf-8",
    )
    db = tmp_path / "data" / "mevzuat.db"
    result = import_manifest_entry(tmp_path, db, _entry(), retrieved_at="2027-01-01T00:00:00+00:00")
    assert result.status == "pending_review"
    assert result.article_count == 2
    pending = pending_imports(db)
    assert len(pending) == 1
    assert pending[0]["review_status"] == "pending_review"
    assert pending[0]["article_count"] == 2


def test_same_file_is_idempotent(tmp_path: Path):
    inbox = tmp_path / "mevzuat" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "ornek.txt").write_text("MADDE 1- Tek madde metni yeterince uzun.", encoding="utf-8")
    db = tmp_path / "data" / "mevzuat.db"
    first = import_manifest_entry(tmp_path, db, _entry())
    second = import_manifest_entry(tmp_path, db, _entry())
    assert first.status == "pending_review"
    assert second.already_present is True
    assert second.status == "already_present"


def test_rejects_path_escape(tmp_path: Path):
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("MADDE 1- Dışarıdaki dosya metni.", encoding="utf-8")
    entry = _entry("../outside.txt")
    with pytest.raises(ValueError, match="dışına çıkamaz"):
        import_manifest_entry(tmp_path, tmp_path / "data" / "mevzuat.db", entry)


def test_rejects_non_https_source(tmp_path: Path):
    (tmp_path / "mevzuat" / "inbox").mkdir(parents=True)
    (tmp_path / "mevzuat" / "inbox" / "ornek.txt").write_text("MADDE 1- Örnek metin.", encoding="utf-8")
    entry = _entry()
    entry["source_url"] = "http://example.com/"
    with pytest.raises(ValueError, match="HTTPS"):
        import_manifest_entry(tmp_path, tmp_path / "data" / "mevzuat.db", entry)


def test_manifest_batch_import(tmp_path: Path):
    inbox = tmp_path / "mevzuat" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "ornek.txt").write_text("MADDE 1- Örnek madde metni.", encoding="utf-8")
    manifest = tmp_path / "mevzuat" / "manifest.json"
    manifest.write_text(json.dumps({"documents": [_entry()]}, ensure_ascii=False), encoding="utf-8")
    results = import_manifest(tmp_path, manifest)
    assert len(results) == 1
    assert results[0].document_key == "yonetmelik:ornek-yonetmelik"
