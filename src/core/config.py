"""Ortam değişkeni tabanlı, tip güvenli uygulama yapılandırması."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from src.core.exceptions import ConfigurationError

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_VALID_PROVIDERS = {"none", "openai", "gemini", "ollama", "custom"}


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _parse_int(value: str | None, default: int, *, min_value: int = 1) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Geçersiz tam sayı yapılandırması: {value!r}") from exc
    if parsed < min_value:
        raise ConfigurationError(f"Yapılandırma değeri en az {min_value} olmalıdır: {parsed}")
    return parsed


def _parse_extensions(value: str | None) -> tuple[str, ...]:
    if not value or not value.strip():
        return (".pdf", ".docx", ".xlsx")
    exts: list[str] = []
    for raw in value.split(","):
        ext = raw.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = f".{ext}"
        if ext not in exts:
            exts.append(ext)
    if not exts:
        raise ConfigurationError("ALLOWED_EXTENSIONS boş olamaz.")
    return tuple(exts)


def load_dotenv_file(env_path: Path) -> None:
    """Harici bağımlılık olmadan .env dosyasını yükler.

    Mevcut sistem ortam değişkenleri her zaman önceliklidir (override edilmez).
    """
    if not env_path.exists() or not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class AppConfig:
    """Uygulamanın değişmez (immutable) yapılandırma nesnesi."""

    app_name: str = "Akıllı Çoklu Belge Doğrulama Sistemi"
    app_env: str = "development"
    app_version: str = "0.1.0-phase1"
    log_level: str = "INFO"

    project_root: Path = _PROJECT_ROOT
    data_dir: Path = _PROJECT_ROOT / "data"
    database_path: Path = _PROJECT_ROOT / "data" / "doc_verifier.db"

    max_file_size_mb: int = 25
    max_files_per_batch: int = 20
    max_uncompressed_zip_mb: int = 100
    allowed_extensions: tuple[str, ...] = (".pdf", ".docx", ".xlsx")

    ocr_enabled: bool = False
    ocr_language: str = "tur+eng"
    tesseract_cmd: str = ""

    llm_provider: str = "none"
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: int = 30

    embedding_provider: str = "none"
    embedding_model: str = ""

    def __post_init__(self) -> None:
        if self.log_level.upper() not in _VALID_LOG_LEVELS:
            raise ConfigurationError(f"Geçersiz LOG_LEVEL: {self.log_level!r}")
        if self.llm_provider.lower() not in _VALID_PROVIDERS:
            raise ConfigurationError(f"Desteklenmeyen LLM_PROVIDER: {self.llm_provider!r}")

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_uncompressed_zip_bytes(self) -> int:
        return self.max_uncompressed_zip_mb * 1024 * 1024

    @property
    def is_ai_configured(self) -> bool:
        """LLM sağlayıcısının ve gerekliyse API anahtarının hazır olup olmadığını döner."""
        provider = self.llm_provider.lower()
        if provider == "none":
            return False
        if provider == "ollama":
            return bool(self.llm_model)
        return bool(self.llm_api_key)

    def ensure_directories(self) -> None:
        """Gerekli çalışma dizinlerini güvenli biçimde oluşturur."""
        for directory in (
            self.data_dir,
            self.uploads_dir,
            self.reports_dir,
            self.logs_dir,
            self.database_path.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(
        cls,
        *,
        env_file: Path | None = None,
        project_root: Path | None = None,
    ) -> AppConfig:
        """Ortam değişkenlerinden (ve varsa .env dosyasından) yapılandırma üretir."""
        root = (project_root or _PROJECT_ROOT).resolve()
        candidate_env = env_file or (root / ".env")
        load_dotenv_file(candidate_env)

        data_dir_raw = os.getenv("DATA_DIR", "").strip()
        data_dir = Path(data_dir_raw).resolve() if data_dir_raw else (root / "data")

        db_path_raw = os.getenv("DATABASE_PATH", "").strip()
        db_path = Path(db_path_raw).resolve() if db_path_raw else (data_dir / "doc_verifier.db")

        return cls(
            app_name=os.getenv("APP_NAME", "Akıllı Çoklu Belge Doğrulama Sistemi").strip(),
            app_env=os.getenv("APP_ENV", "development").strip().lower(),
            app_version=os.getenv("APP_VERSION", "0.1.0-phase1").strip(),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
            project_root=root,
            data_dir=data_dir,
            database_path=db_path,
            max_file_size_mb=_parse_int(os.getenv("MAX_FILE_SIZE_MB"), 25),
            max_files_per_batch=_parse_int(os.getenv("MAX_FILES_PER_BATCH"), 20),
            max_uncompressed_zip_mb=_parse_int(os.getenv("MAX_UNCOMPRESSED_ZIP_MB"), 100),
            allowed_extensions=_parse_extensions(os.getenv("ALLOWED_EXTENSIONS")),
            ocr_enabled=_parse_bool(os.getenv("OCR_ENABLED"), False),
            ocr_language=os.getenv("OCR_LANGUAGE", "tur+eng").strip() or "tur+eng",
            tesseract_cmd=os.getenv("TESSERACT_CMD", "").strip(),
            llm_provider=os.getenv("LLM_PROVIDER", "none").strip().lower() or "none",
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "").strip(),
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
            llm_timeout_seconds=_parse_int(os.getenv("LLM_TIMEOUT_SECONDS"), 30),
            embedding_provider=os.getenv("EMBEDDING_PROVIDER", "none").strip().lower() or "none",
            embedding_model=os.getenv("EMBEDDING_MODEL", "").strip(),
        )
