"""Thread-safe, WAL ve yabancı anahtar destekli SQLite bağlantı yöneticisi."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from src.core.exceptions import DatabaseError
from src.core.logger import get_logger

logger = get_logger("database.connection")


class DatabaseManager:
    """SQLite veritabanı bağlantısı ve işlem (transaction) yönetimini üstlenir."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._lock = threading.RLock()

    def _create_connection(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            conn = sqlite3.connect(
                str(self.database_path),
                timeout=30.0,
                check_same_thread=False,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            return conn
        except sqlite3.Error as exc:
            logger.error("SQLite bağlantısı kurulamadı: %s", exc)
            raise DatabaseError(f"Veritabanı bağlantısı kurulamadı: {exc}") from exc

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Otomatik commit/rollback yapan güvenli SQLite bağlantı bağlamı."""
        with self._lock:
            conn = self._create_connection()
            try:
                yield conn
                conn.commit()
            except sqlite3.Error as exc:
                conn.rollback()
                logger.error("SQLite işlem hatası, rollback yapıldı: %s", exc)
                raise DatabaseError(f"Veritabanı işlemi başarısız: {exc}") from exc
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def ping(self) -> bool:
        """Veritabanı bağlantısının sağlıklı olup olmadığını test eder."""
        try:
            with self.connection() as conn:
                row = conn.execute("SELECT 1 AS ok;").fetchone()
                return bool(row and row["ok"] == 1)
        except DatabaseError:
            return False
