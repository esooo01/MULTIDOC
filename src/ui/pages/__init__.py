"""MULTIDOC AI UI sayfaları."""

from src.ui.pages.archive import render_archive_page
from src.ui.pages.dashboard import render_dashboard_page
from src.ui.pages.module_status import render_planned_module_page
from src.ui.pages.settings import render_settings_page
from src.ui.pages.upload import render_upload_page

__all__ = [
    "render_archive_page",
    "render_dashboard_page",
    "render_planned_module_page",
    "render_settings_page",
    "render_upload_page",
]
