"""Kullanıcı hesapları: özetlenmiş parola ve hesap başına ayrı veri klasörü."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path

from src.core.config import AppConfig

_USERNAME = re.compile(r"[a-z0-9_.-]{3,30}")
MIN_PASSWORD = 8
_ITERATIONS = 600_000
_MAX_FAILURES = 5
_LOCK_SECONDS = 60


class AuthError(Exception):
    """Kullanıcıya gösterilebilecek giriş/kayıt hatası."""


@dataclass(frozen=True)
class Account:
    id: int
    username: str


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)


class AccountStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    failures INTEGER NOT NULL DEFAULT 0,
                    locked_until REAL NOT NULL DEFAULT 0
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=10)

    def has_accounts(self) -> bool:
        with closing(self._connect()) as conn:
            return conn.execute("SELECT 1 FROM accounts LIMIT 1").fetchone() is not None

    def create(self, username: str, password: str) -> Account:
        name = username.strip().lower()
        if not _USERNAME.fullmatch(name):
            raise AuthError(
                "Kullanıcı adı 3-30 karakter olmalı; Türkçe harf ve boşluk kullanmayın."
            )
        if len(password) < MIN_PASSWORD:
            raise AuthError(f"Parola en az {MIN_PASSWORD} karakter olmalı.")
        salt = secrets.token_bytes(16)
        try:
            with closing(self._connect()) as conn, conn:
                cursor = conn.execute(
                    "INSERT INTO accounts (username, salt, password_hash) VALUES (?, ?, ?)",
                    (name, salt, _hash(password, salt)),
                )
        except sqlite3.IntegrityError as exc:
            raise AuthError("Bu kullanıcı adı alınmış.") from exc
        return Account(cursor.lastrowid, name)

    def verify(self, username: str, password: str) -> Account:
        name = username.strip().lower()
        wrong = AuthError("Kullanıcı adı ya da parola hatalı.")
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, salt, password_hash, failures, locked_until "
                "FROM accounts WHERE username = ?",
                (name,),
            ).fetchone()
            if row is None:
                _hash(password, b"0" * 16)  # yanıt süresi kullanıcı adını ele vermesin
                raise wrong
            account_id, salt, expected, failures, locked_until = row
            if time.time() < locked_until:
                raise AuthError("Çok fazla hatalı deneme. Bir dakika sonra tekrar deneyin.")
            if not hmac.compare_digest(_hash(password, salt), expected):
                failures += 1
                locked = time.time() + _LOCK_SECONDS if failures >= _MAX_FAILURES else 0
                with conn:
                    conn.execute(
                        "UPDATE accounts SET failures = ?, locked_until = ? WHERE id = ?",
                        (0 if locked else failures, locked, account_id),
                    )
                raise wrong
            with conn:
                conn.execute("UPDATE accounts SET failures = 0 WHERE id = ?", (account_id,))
        return Account(account_id, name)


def config_for(base: AppConfig, account_id: int) -> AppConfig:
    """İlk hesap mevcut arşivi devralır; diğerlerinin verisi ayrı klasördedir."""
    if account_id == 1:
        return base
    folder = base.data_dir / "users" / str(account_id)
    return replace(base, data_dir=folder, database_path=folder / "doc_verifier.db")
