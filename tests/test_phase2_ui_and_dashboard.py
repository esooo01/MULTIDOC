"""Aşama 2 (Kullanıcı Arayüzü ve Dashboard Servisi) birim ve duman testleri."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.core.config import AppConfig
from src.database.connection import DatabaseManager
from src.database.repositories import AnalysisRunRepository, DocumentRepository, ReportRepository
from src.database.schema import initialize_database
from src.models.analysis import AnalysisRun, ReportRecord
from src.models.document import DocumentRecord, utc_now_iso
from src.models.enums import AnalysisStatus, DocumentStatus, DocumentType, FileFormat
from src.services.container import build_application
from src.services.dashboard_service import DashboardService
from src.ui.charts import (
    build_doc_type_distribution_figure,
    build_risk_distribution_figure,
)
from src.ui.components import KpiCardData, build_kpi_grid_html, compact_html
from src.ui.constants import NAV_ITEMS, PLANNED_MODULES, format_file_size


class TestDashboardService(unittest.TestCase):
    def test_empty_database_returns_zero_metrics_without_fake_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(Path(tmp) / "empty.db")
            initialize_database(db)
            snapshot = DashboardService(db).get_snapshot()

            self.assertEqual(snapshot.total_documents, 0)
            self.assertEqual(snapshot.analyzed_documents, 0)
            self.assertEqual(snapshot.total_inconsistencies, 0)
            self.assertEqual(snapshot.critical_risks, 0)
            self.assertEqual(snapshot.total_reports, 0)
            self.assertFalse(snapshot.has_risk_data)
            self.assertFalse(snapshot.has_doc_type_data)
            self.assertEqual(snapshot.recent_analyses, [])
            self.assertEqual(snapshot.recent_documents, [])

    def test_populated_database_computes_accurate_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(Path(tmp) / "populated.db")
            initialize_database(db)

            doc_repo = DocumentRepository(db)
            run_repo = AnalysisRunRepository(db)
            rep_repo = ReportRepository(db)

            d1 = DocumentRecord(
                original_filename="Sozlesme_A.pdf",
                safe_filename="Sozlesme_A.pdf",
                storage_path="data/uploads/Sozlesme_A.pdf",
                file_format=FileFormat.PDF,
                size_bytes=1200,
                sha256="1" * 64,
                doc_type=DocumentType.CONTRACT,
                status=DocumentStatus.PARSED,
            )
            d2 = DocumentRecord(
                original_filename="Fatura_01.pdf",
                safe_filename="Fatura_01.pdf",
                storage_path="data/uploads/Fatura_01.pdf",
                file_format=FileFormat.PDF,
                size_bytes=800,
                sha256="2" * 64,
                doc_type=DocumentType.INVOICE,
                status=DocumentStatus.UPLOADED,
            )
            d3 = DocumentRecord(
                original_filename="Odeme_Plani.xlsx",
                safe_filename="Odeme_Plani.xlsx",
                storage_path="data/uploads/Odeme_Plani.xlsx",
                file_format=FileFormat.XLSX,
                size_bytes=2048,
                sha256="3" * 64,
                doc_type=DocumentType.PAYMENT_PLAN,
                status=DocumentStatus.PARSED,
            )
            for doc in (d1, d2, d3):
                doc_repo.add(doc)

            run = AnalysisRun(
                title="Sözleşme Seti Kontrolü",
                document_ids=[d1.id, d3.id],
                status=AnalysisStatus.COMPLETED,
                completed_at=utc_now_iso(),
            )
            run_repo.add(run)

            rep_repo.add(
                ReportRecord(
                    analysis_run_id=run.id,
                    file_path="data/reports/rapor.pdf",
                    sha256="4" * 64,
                    size_bytes=4096,
                )
            )

            # Gerçek bulgu ve eksik öğe satırları ekle.
            with db.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO findings (
                        id, analysis_run_id, finding_type, title, description,
                        risk_level, rationale, confidence, sources_json, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        "f1",
                        run.id,
                        "tutarsizlik",
                        "Tutar Uyuşmazlığı",
                        "Sözleşme ve ödeme planı toplamı farklı.",
                        "critical",
                        "Toplam bedel eşleşmiyor.",
                        0.95,
                        json.dumps([]),
                        json.dumps({}),
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO findings (
                        id, analysis_run_id, finding_type, title, description,
                        risk_level, rationale, confidence, sources_json, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        "f2",
                        run.id,
                        "anlamsal_celiski",
                        "Teslim Tarihi Çelişkisi",
                        "Madde 4 ile ek protokol tarihi çelişiyor.",
                        "high",
                        "İki farklı teslim koşulu.",
                        0.82,
                        json.dumps([]),
                        json.dumps({}),
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO missing_items (
                        id, analysis_run_id, item_kind, requirement_name,
                        description, risk_level, rationale
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        "m1",
                        run.id,
                        "document",
                        "Vergi Levhası",
                        "Zorunlu vergi levhası yüklenmemiş.",
                        "critical",
                        "Belge setinde zorunlu.",
                    ),
                )

            snapshot = DashboardService(db).get_snapshot()
            self.assertEqual(snapshot.total_documents, 3)
            self.assertEqual(snapshot.analyzed_documents, 2)
            self.assertEqual(snapshot.total_inconsistencies, 2)
            # 1 critical finding + 1 critical missing item = 2
            self.assertEqual(snapshot.critical_risks, 2)
            self.assertEqual(snapshot.total_reports, 1)
            self.assertEqual(snapshot.total_analyses, 1)
            self.assertEqual(snapshot.total_missing_items, 1)
            self.assertEqual(snapshot.risk_distribution["critical"], 2)
            self.assertEqual(snapshot.risk_distribution["high"], 1)
            self.assertEqual(snapshot.risk_distribution["medium"], 0)
            self.assertEqual(snapshot.risk_distribution["low"], 0)
            self.assertEqual(snapshot.doc_type_distribution["Sözleşme"], 1)
            self.assertEqual(snapshot.doc_type_distribution["Fatura"], 1)
            self.assertEqual(snapshot.doc_type_distribution["Ödeme Planı"], 1)
            self.assertEqual(len(snapshot.recent_analyses), 1)
            self.assertEqual(snapshot.recent_analyses[0].finding_count, 2)
            self.assertEqual(len(snapshot.recent_documents), 3)

    def test_container_exposes_dashboard_service(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = AppConfig(
                project_root=root,
                data_dir=root / "data",
                database_path=root / "data" / "app.db",
            )
            container = build_application(cfg, enable_console_logging=False)
            snap = container.dashboard_service.get_snapshot()
            self.assertEqual(snap.total_documents, 0)
            for handler in list(container.logger.handlers):
                handler.close()
                container.logger.removeHandler(handler)


class TestUIConstantsAndCharts(unittest.TestCase):
    def test_required_sidebar_navigation_items_exist(self) -> None:
        expected_labels = [
            "Genel Bakış",
            "Belge Yükleme",
            "Belge Arşivi",
            "Çoklu Belge Analizi",
            "Tutarsızlık Tespiti",
            "Risk Analizi",
            "Hukuki İnceleme",
            "Hukuki Sohbet",
            "Yazışma Hazırlama",
            "Bilgi Ağı",
            "Sürüm Karşılaştırma",
            "Analiz Raporları",
            "Ayarlar",
        ]
        self.assertEqual([item.label for item in NAV_ITEMS], expected_labels)

    def test_planned_modules_cover_all_unimplemented_pages(self) -> None:
        self.assertEqual(PLANNED_MODULES, {})

    def test_format_file_size(self) -> None:
        self.assertEqual(format_file_size(512), "512 B")
        self.assertEqual(format_file_size(2048), "2.0 KB")
        self.assertEqual(format_file_size(3 * 1024 * 1024), "3.00 MB")

    def test_plotly_charts_build_valid_figures(self) -> None:
        risk_fig = build_risk_distribution_figure({"low": 1, "medium": 2, "high": 1, "critical": 3})
        self.assertEqual(len(risk_fig.data), 1)
        self.assertEqual(list(risk_fig.data[0].y), [1, 2, 1, 3])

        doc_fig = build_doc_type_distribution_figure({"Sözleşme": 2, "Fatura": 1})
        self.assertEqual(len(doc_fig.data), 1)
        self.assertEqual(list(doc_fig.data[0].values), [2, 1])


    def test_compact_html_and_kpi_grid_prevent_markdown_code_blocks(self) -> None:
        raw = """
            <div class="outer">

              <div class="inner">Merhaba</div>
            </div>
        """
        compacted = compact_html(raw)
        self.assertNotIn("\n", compacted)
        self.assertNotIn("    ", compacted)
        self.assertEqual(compacted, '<div class="outer"><div class="inner">Merhaba</div></div>')

        cards = [
            KpiCardData(
                label=f"Kart {i}",
                value=i,
                note="Açıklama",
                icon="▤",
                accent_color="#2563EB",
                icon_bg="#EFF6FF",
                icon_color="#1D4ED8",
            )
            for i in range(5)
        ]
        grid_html = build_kpi_grid_html(cards)
        self.assertNotIn("\n", grid_html)
        self.assertNotIn("    ", grid_html)
        self.assertEqual(grid_html.count('class="md-kpi-card"'), 5)
        self.assertIn('class="md-kpi-grid"', grid_html)

    def test_custom_css_overrides_streamlit_headings_and_prevents_wrap(self) -> None:
        from src.ui.styles import CUSTOM_CSS

        self.assertIn('div[data-testid="stMarkdownContainer"] h1.md-hero-title', CUSTOM_CSS)
        self.assertIn("color: #FFFFFF !important;", CUSTOM_CSS)
        self.assertIn('div[data-testid="stMarkdownContainer"] h2.md-page-title', CUSTOM_CSS)
        self.assertIn('div[data-testid="stMarkdownContainer"] h3.md-card-title', CUSTOM_CSS)
        self.assertIn("white-space: nowrap;", CUSTOM_CSS)
        self.assertIn("flex-wrap: wrap;", CUSTOM_CSS)
        self.assertIn('stHeaderActionElements', CUSTOM_CSS)


class TestStreamlitAppSmoke(unittest.TestCase):
    def test_dashboard_renders_five_kpi_cards_without_html_leakage(self) -> None:
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Streamlit kurulu değil.")

        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        self.assertFalse(at.exception, f"Dashboard açılışında hata: {at.exception}")

        combined_md = "\n".join(md.value for md in at.markdown)
        self.assertEqual(combined_md.count('class="md-kpi-card"'), 5)
        for label in (
            "Toplam Belge",
            "Analiz Edilen Belge",
            "Tespit Edilen Tutarsızlık",
            "Kritik Risk",
            "Oluşturulan Rapor",
        ):
            self.assertIn(label, combined_md)
        self.assertNotIn("```", combined_md)
        self.assertNotIn("&lt;div", combined_md)
        # Hiçbir HTML bloğu satır başı girinti veya boş satır içermemeli (CommonMark kod bloğu koruması).
        for md in at.markdown:
            self.assertNotIn("\n    ", md.value)
            self.assertNotIn("\n\n", md.value)

    def test_all_navigation_pages_render_without_exceptions(self) -> None:
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Streamlit kurulu değil.")

        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        self.assertFalse(at.exception, f"İlk açılışta hata: {at.exception}")

        # Tüm 10 sol menü sayfasına sırayla geçiş yaparak render hatası ve ham HTML sızıntısı olmadığını doğrula.
        for item in NAV_ITEMS:
            at.session_state["active_page"] = item.key
            at.run()
            self.assertFalse(
                at.exception,
                f"'{item.label}' sayfasında hata oluştu: {at.exception}",
            )
            for md in at.markdown:
                self.assertNotIn(
                    "\n    ",
                    md.value,
                    f"'{item.label}' sayfasında girintili HTML bloğu (kod bloğu riski) bulundu!",
                )
                self.assertNotIn(
                    "\n\n",
                    md.value,
                    f"'{item.label}' sayfasında boş satır içeren HTML bloğu bulundu!",
                )

    def test_page_switch_from_reports_to_settings_leaves_no_stale_elements(self) -> None:
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Streamlit kurulu değil.")

        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()

        at.session_state["active_page"] = "reports"
        at.run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Analiz Raporları" in m.value for m in at.markdown))

        at.session_state["active_page"] = "settings"
        at.run()
        self.assertFalse(at.exception)
        combined_md = "\n".join(md.value for md in at.markdown)
        self.assertIn("Uygulama &amp; Güvenlik Ayarları", combined_md)
        self.assertNotIn("Ön Koşullar", combined_md)
        self.assertFalse(any("PDF Raporu" in b.label for b in at.button))

    def test_dashboard_renders_plotly_charts_with_isolated_temp_database(self) -> None:
        try:
            import logging
            import os
            import streamlit as st
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest("Streamlit kurulu değil.")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "temp_charts.db"
            db = DatabaseManager(db_path)
            initialize_database(db)

            doc_repo = DocumentRepository(db)
            run_repo = AnalysisRunRepository(db)
            d1 = DocumentRecord(
                original_filename="Sozlesme.pdf",
                safe_filename="Sozlesme.pdf",
                storage_path="data/uploads/Sozlesme.pdf",
                file_format=FileFormat.PDF,
                size_bytes=1024,
                sha256="a" * 64,
                doc_type=DocumentType.CONTRACT,
                status=DocumentStatus.PARSED,
            )
            doc_repo.add(d1)
            run = AnalysisRun(
                title="Test Analizi",
                document_ids=[d1.id],
                status=AnalysisStatus.COMPLETED,
                completed_at=utc_now_iso(),
            )
            run_repo.add(run)
            with db.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO findings (
                        id, analysis_run_id, finding_type, title, description,
                        risk_level, rationale, confidence, sources_json, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    ("f1", run.id, "tutarsizlik", "Tutar", "Fark", "high", "Sebep", 0.9, "[]", "{}"),
                )

            old_data_dir = os.environ.get("DATA_DIR")
            old_db_path = os.environ.get("DATABASE_PATH")
            try:
                os.environ["DATA_DIR"] = str(root / "data")
                os.environ["DATABASE_PATH"] = str(db_path)
                st.cache_resource.clear()

                app_path = str(Path(__file__).resolve().parents[1] / "app.py")
                at = AppTest.from_file(app_path, default_timeout=15)
                at.run()
                self.assertFalse(at.exception, f"Grafikli dashboard hatası: {at.exception}")
                plotly_elements = at.get("plotly_chart")
                self.assertEqual(len(plotly_elements), 2)
            finally:
                if old_data_dir is None:
                    os.environ.pop("DATA_DIR", None)
                else:
                    os.environ["DATA_DIR"] = old_data_dir
                if old_db_path is None:
                    os.environ.pop("DATABASE_PATH", None)
                else:
                    os.environ["DATABASE_PATH"] = old_db_path
                app_logger = logging.getLogger("doc_verifier")
                for handler in list(app_logger.handlers):
                    handler.close()
                    app_logger.removeHandler(handler)
                st.cache_resource.clear()


if __name__ == "__main__":
    unittest.main()
