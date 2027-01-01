import pymupdf
from streamlit.testing.v1 import AppTest

from src.legal.corpus import corpus_status, import_project_pdfs


def test_any_numbered_pdf_is_imported_and_broken_one_skipped(tmp_path):
    folder = tmp_path / "mevzuat"
    folder.mkdir()
    pdf = pymupdf.open()
    pdf.new_page().insert_text((50, 50), "MADDE 1 - Test devleti bir Cumhuriyettir.")
    pdf.save(folder / "2709.pdf")
    (folder / "9999.pdf").write_bytes(b"bozuk")
    import_project_pdfs(tmp_path, tmp_path / "data" / "m.db")
    rows = corpus_status(tmp_path / "data" / "m.db")
    assert [(r["law_no"], r["article_count"]) for r in rows] == [("2709", 1)]


def _page():
    from src.services.container import build_application
    from src.ui.pages.assistant import render_assistant_page

    render_assistant_page(build_application(enable_console_logging=False))


def test_chat_replies():
    at = AppTest.from_function(_page, default_timeout=60).run()
    at.chat_input[0].set_value("deneme süresi kaç ay").run()
    assert not at.exception
    assert len(at.chat_message) == 2
