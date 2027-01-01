from src.legal.verifier import verify_answer_citations

SOURCES = [
    (
        "4857",
        "Madde 15",
        "İş sözleşmesine deneme kaydı konulduğunda deneme süresi en çok iki ay olabilir. "
        "Toplu iş sözleşmesiyle dört aya kadar uzatılabilir.",
    ),
    (
        "6098",
        "MADDE 445",
        "Rekabet yasağının süresi özel durum ve koşullar dışında iki yılı aşamaz.",
    ),
]
LAW_NAMES = {"4857": "İş Kanunu", "6098": "Türk Borçlar Kanunu"}


def test_numbered_law_and_article_reference_is_verified():
    answer = "4857 sayılı İş Kanunu'nun 15. maddesine göre deneme süresi en çok iki aydır."
    report = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert report.status == "source_ids_verified"
    assert report.verified_count == 1


def test_named_law_reference_is_verified():
    answer = "İş Kanunu m. 15 uyarınca deneme süresi en çok iki aydır."
    report = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert report.status == "source_ids_verified"


def test_unknown_article_reference_is_not_verified():
    answer = "4857 sayılı İş Kanunu'nun 99. maddesi bunu düzenler."
    report = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert report.status == "needs_review"
    assert report.unverified_count == 1


def test_missing_citation_is_flagged():
    answer = "Deneme süresi en fazla iki ay olabilir."
    report = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert report.status == "missing_citations"


def test_unqualified_article_is_verified_only_when_unambiguous():
    answer = "Madde 15 uyarınca deneme süresi en fazla iki aydır."
    report = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert report.status == "source_ids_verified"


def test_long_quotation_must_exist_in_retrieved_sources():
    answer = (
        '4857 sayılı İş Kanunu m. 15 uyarınca: '
        '“İş sözleşmesine deneme kaydı konulduğunda deneme süresi en çok iki ay olabilir.”'
    )
    good = verify_answer_citations(answer, SOURCES, LAW_NAMES)
    assert good.unsupported_quotes == ()

    bad_answer = (
        '4857 sayılı İş Kanunu m. 15 uyarınca: '
        '“İşveren istediği zaman deneme süresini sınırsız biçimde uzatabilir.”'
    )
    bad = verify_answer_citations(bad_answer, SOURCES, LAW_NAMES)
    assert bad.status == "needs_review"
    assert len(bad.unsupported_quotes) == 1
