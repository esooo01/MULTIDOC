"""MULTIDOC AI uygulama giriş noktası.

Kullanım:
  - Streamlit kurumsal arayüzü (Aşama 2):
        streamlit run app.py
  - CLI altyapı sağlık kontrolü (harici paket gerektirmez):
        python app.py --check
        python app.py --check --json
"""

from __future__ import annotations

import json
import sys

from src.auth.accounts import config_for
from src.core.config import AppConfig
from src.services.container import ApplicationContainer, build_application


def run_cli_health_check(*, as_json: bool = False) -> int:
    """Altyapı bileşenlerini başlatır ve gerçek sağlık kontrolü çıktısı üretir."""
    container = build_application(enable_console_logging=not as_json)
    report = container.health_service.check()

    if as_json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print("=" * 68)
        print(f"  MULTIDOC AI — {report.app_name} (v{report.app_version})")
        print("=" * 68)
        print(f"  Ortam            : {report.environment}")
        print(f"  Genel Sağlık     : {'SAĞLIKLI' if report.is_healthy else 'SORUNLU'}")
        print(f"  Dizinler         : {'HAZIR' if report.directories_ok else 'EKSİK'}")
        print(f"  SQLite DB        : {'BAĞLI' if report.database_ok else 'HATA'} ({report.database_path})")
        print(f"  Tablo Sayısı     : {len(report.tables)} ({', '.join(report.tables)})")
        print(
            f"  Kayıtlar         : {report.document_count} belge | "
            f"{report.analysis_count} analiz | {report.report_count} rapor"
        )
        print(
            f"  AI Sağlayıcı     : {report.ai_provider} "
            f"({'yapılandırılmış' if report.ai_configured else 'çevrimdışı fallback'})"
        )
        print(f"  OCR              : {'etkin' if report.ocr_enabled else 'devre dışı'}")
        print("-" * 68)
        print("  Bağımlılık Durumu (İlgili Aşama):")
        for dep in report.dependencies:
            status = "KURULU  " if dep.installed else "BEKLİYOR"
            print(f"    [{status}] {dep.display_name:<30} ({dep.phase})")
        print("=" * 68)
        print("  Not: Aşama 1–10 tamamlanmıştır (OCR opsiyonel, canlı LLM API anahtarı isteğe bağlıdır).")
        print("       PDF raporlama Aşama 12'de eklenecektir.")
    return 0 if report.is_healthy else 1


def _get_streamlit_container(account_id: int | None) -> ApplicationContainer:
    """Her hesap için ayrı ApplicationContainer örneğini önbelleğe alır."""
    import streamlit as st

    @st.cache_resource(show_spinner=False)
    def _create(account_id: int | None, data_dir: str) -> ApplicationContainer:
        config = AppConfig.from_env()
        if account_id is not None:
            config = config_for(config, account_id)
        return build_application(config, enable_console_logging=False)

    return _create(account_id, str(AppConfig.from_env().data_dir))


def run_streamlit_app() -> None:
    """MULTIDOC AI modüler Streamlit kullanıcı arayüzünü başlatır."""
    from src.ui import run_ui
    from src.ui.auth import auth_enabled, render_logout, require_user

    user = require_user() if auth_enabled() else None
    run_ui(_get_streamlit_container(user.id if user else None))
    if user:
        render_logout(user)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if "--check" in args:
        return run_cli_health_check(as_json="--json" in args)

    # Doğrudan python app.py çalıştırıldığında Streamlit yoksa CLI kontrolüne düşer.
    try:
        import streamlit  # noqa: F401
    except ImportError:
        return run_cli_health_check(as_json=False)

    run_streamlit_app()
    return 0


if __name__ == "__main__":
    exit_code = main()
    if "--check" in sys.argv[1:]:
        raise SystemExit(exit_code)
