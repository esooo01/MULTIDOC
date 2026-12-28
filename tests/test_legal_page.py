"""Hukuki İnceleme sayfası testi."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

from src.models.document import DocumentPage
from src.ui.pages.legal import document_findings

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class TestLegalPage(unittest.TestCase):
    def test_context_comes_from_whole_document(self) -> None:
        pages = [
            DocumentPage(index=0, text="İşveren ile işçi anlaşmıştır."),
            DocumentPage(index=1, text="Deneme süresi 6 ay olarak uygulanır."),
        ]
        found = document_findings(pages)

        self.assertEqual([(place, f.article) for place, f in found], [("2", 15)])

    def test_page_opens_with_demo_documents(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            env = {"MULTIDOC_AUTH": "0", "DATA_DIR": tmp,
                   "DATABASE_PATH": str(Path(tmp) / "doc_verifier.db")}
            with mock.patch.dict(os.environ, env):
                page = AppTest.from_file(APP, default_timeout=60).run()
                next(b for b in page.button if "Demo" in b.label).click().run()
                page.session_state["active_page"] = "legal"
                page.run()

                self.assertFalse(page.exception)
                self.assertFalse([e.value for e in page.error])
                self.assertEqual(len(page.selectbox), 1)


if __name__ == "__main__":
    unittest.main()
