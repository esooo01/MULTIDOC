"""Hassas veri maskelemeli, dönen dosyalı yapılandırılmış loglama altyapısı."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1***"),
    (re.compile(r"\bsk-[A-Za-z0-9\-_]{10,}\b"), "sk-***"),
    (re.compile(r"\bAIza[A-Za-z0-9\-_]{16,}\b"), "AIza***"),
    (
        re.compile(r"((?:api[_-]?key|token|secret|password)\s*[=:]\s*)['\"]?[^\s'\"]+['\"]?", re.IGNORECASE),
        r"\1***",
    ),
)

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def sanitize_log_text(text: str) -> str:
    """Log mesajındaki olası gizli anahtarları ve belirteçleri maskeler."""
    sanitized = text
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class SensitiveDataFilter(logging.Filter):
    """Log kayıtlarına yazılmadan önce hassas bilgileri maskeleyen filtre."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        sanitized = sanitize_log_text(rendered)
        if sanitized != rendered:
            record.msg = sanitized
            record.args = ()
        return True


def setup_logging(
    logs_dir: Path,
    *,
    level: str = "INFO",
    log_filename: str = "doc_verifier.log",
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 5,
    enable_console: bool = True,
) -> logging.Logger:
    """Uygulama kök logger'ını güvenli ve tekrar çağrılabilir biçimde yapılandırır."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("doc_verifier")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    # Önceki handler'ları temizleyip dosya kilitlerini serbest bırak (idempotent).
    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        try:
            existing.close()
        except Exception:
            pass

    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)
    sensitive_filter = SensitiveDataFilter()

    file_handler = RotatingFileHandler(
        filename=logs_dir / log_filename,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(sensitive_filter)
    logger.addHandler(file_handler)

    if enable_console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.addFilter(sensitive_filter)
        logger.addHandler(console_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Modül adına göre `doc_verifier.<name>` alt logger'ı döner."""
    suffix = name.removeprefix("doc_verifier.")
    return logging.getLogger(f"doc_verifier.{suffix}")
