from pathlib import Path

import pytest

from src.legal import assistant
from src.legal.approved_legislation import review_legislation_version
from src.legal.legislation_ingest import import_manifest_entry
from src.legal.publish import export_published, load_published
from src.legal.verifier import verify_answer_citations


@pytest.mark.parametrize("question, law, number", [
    ("İhbar süreleri nedir?", "4857", 17),
    ("Fazla mesai ücreti nasıl hesaplanır?", "4857", 41),
    ("Kiracı kirayı ödemezse ne olur?", "6098", 315),
    ("Ayıplı mal aldım ne yapabilirim?", "6502", 11),
    ("Cayma hakkı kaç gündür?", "6502", 48),
    ("İşten haksız çıkarıldım", "4857", 18),
    ("Yıllık izin kaç gün?", "4857", 53),
    ("Deneme süresi en fazla kaç ay olabilir?", "4857", 15),
])
def test_everyday_questions_find_the_article(tmp_path, monkeypatch, question, law, number):
    monkeypatch.setattr(assistant, "CORPUS_DB", tmp_path / "m.db")
    first = assistant.search(question)[0]
    assert (first[0], first[1].split()[-1]) == (law, str(number))


def test_severance_reports_missing_law_instead_of_unrelated_articles(tmp_path, monkeypatch):
    if (assistant.PROJECT_ROOT / "mevzuat" / "1475.pdf").is_file():
        pytest.skip("1475 eklenmiş")
    monkeypatch.setattr(assistant, "CORPUS_DB", tmp_path / "m.db")
    question = "Kıdem tazminatı şartları nelerdir?"
    assert assistant.missing_laws(question) == ["1475"]
    assert assistant.search(question) == []


SOURCES = [("4857", "Madde 15", "x"), ("4857", "Madde 17", "y")]


@pytest.mark.parametrize("answer", [
    "İş Kanunu madde 15 ve 99 uyarınca.",
    "İş Kanunu'nun 15 ve 99. maddeleri uyarınca.",
    "İş K. m.15, 17 ve 99",
    "4857 sayılı İş Kanunu'nun 99 uncu maddesi",
    "TBK m.15 uyarınca.",
])
def test_wrong_citations_are_not_verified(answer):
    assert verify_answer_citations(answer, SOURCES).status == "needs_review"


@pytest.mark.parametrize("answer", [
    "4857 sayılı İş Kanunu'nun 15 inci maddesi",
    "İş Kanunu madde 15 ve 17 uyarınca.",
    "İş Kanunu m.15 ve 2 ay süre vardır.",
])
def test_correct_citations_are_verified(answer):
    assert verify_answer_citations(answer, SOURCES).status == "source_ids_verified"


def test_only_approved_legislation_is_published(tmp_path: Path):
    (tmp_path / "mevzuat").mkdir()
    local = tmp_path / "local.db"
    for name in ("a", "b"):
        (tmp_path / f"{name}.txt").write_text(f"MADDE 1 - {name} metni burada.", encoding="utf-8")
        import_manifest_entry(tmp_path, local, dict(
            document_key=f"test:{name}", document_type="Kanun", title=name, publisher="p",
            source_url="https://example.org", local_path=f"{name}.txt"))
    review_legislation_version(local, 1, "approved", reviewer="r", note="n")
    assert export_published(tmp_path, local) == 1
    site = tmp_path / "site.db"
    assert load_published(tmp_path, site) == 1
    assert load_published(tmp_path, site) == 0


def test_reference_inside_source_article_is_not_flagged():
    sources = [("4857", "Madde 41", "Madde 41 - 42 ve 43 üncü maddelerde sayılan hallerde ücret artırılır.")]
    answer = "42 ve 43 üncü maddelerinde sayılan hallerde artırılır (İş Kanunu - Madde 41)."
    assert verify_answer_citations(answer, sources).status == "source_ids_verified"
    wrong = "İş Kanunu madde 43 uyarınca (İş Kanunu - Madde 41)."
    assert verify_answer_citations(wrong, sources).status == "needs_review"
