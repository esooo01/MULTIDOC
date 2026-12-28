"""SQLite veritabanı şeması ve sürüm takip mekanizması."""

from __future__ import annotations

from src.core.logger import get_logger
from src.database.connection import DatabaseManager
from src.models.document import utc_now_iso

logger = get_logger("database.schema")

CURRENT_SCHEMA_VERSION = 2

_MIGRATION_V1_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id                TEXT PRIMARY KEY,
    original_filename TEXT NOT NULL,
    safe_filename     TEXT NOT NULL,
    storage_path      TEXT NOT NULL,
    file_format       TEXT NOT NULL CHECK (file_format IN ('pdf', 'docx', 'xlsx')),
    size_bytes        INTEGER NOT NULL CHECK (size_bytes >= 0),
    sha256            TEXT NOT NULL,
    doc_type          TEXT NOT NULL DEFAULT 'diger',
    version_group     TEXT NOT NULL,
    version_number    INTEGER NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    page_count        INTEGER NOT NULL DEFAULT 0 CHECK (page_count >= 0),
    status            TEXT NOT NULL DEFAULT 'yuklendi',
    notes             TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_sha256 ON documents(sha256);
CREATE INDEX IF NOT EXISTS idx_documents_version_group ON documents(version_group, version_number);
CREATE INDEX IF NOT EXISTS idx_documents_doc_type ON documents(doc_type);

CREATE TABLE IF NOT EXISTS document_pages (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id       TEXT NOT NULL,
    page_index        INTEGER NOT NULL,
    page_label        TEXT NOT NULL DEFAULT '',
    extraction_method TEXT NOT NULL DEFAULT 'native',
    content_text      TEXT NOT NULL DEFAULT '',
    metadata_json     TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    UNIQUE (document_id, page_index)
);

CREATE TABLE IF NOT EXISTS extracted_entities (
    id                TEXT PRIMARY KEY,
    document_id       TEXT NOT NULL,
    entity_type       TEXT NOT NULL,
    raw_value         TEXT NOT NULL,
    normalized_value  TEXT NOT NULL,
    page_number       INTEGER,
    sheet_name        TEXT,
    cell_range        TEXT,
    section           TEXT,
    excerpt           TEXT NOT NULL DEFAULT '',
    confidence        REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    extraction_method TEXT NOT NULL DEFAULT 'rule',
    attributes_json   TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_entities_document ON extracted_entities(document_id);
CREATE INDEX IF NOT EXISTS idx_entities_type_norm ON extracted_entities(entity_type, normalized_value);

CREATE TABLE IF NOT EXISTS document_requirements (
    id              TEXT PRIMARY KEY,
    profile_name    TEXT NOT NULL,
    doc_type        TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    is_mandatory    INTEGER NOT NULL DEFAULT 1 CHECK (is_mandatory IN (0, 1)),
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id            TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'bekliyor',
    ai_enabled    INTEGER NOT NULL DEFAULT 0 CHECK (ai_enabled IN (0, 1)),
    ai_provider   TEXT NOT NULL DEFAULT 'none',
    summary_json  TEXT NOT NULL DEFAULT '{}',
    error_message TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    completed_at  TEXT
);

CREATE TABLE IF NOT EXISTS analysis_run_documents (
    analysis_run_id TEXT NOT NULL,
    document_id     TEXT NOT NULL,
    PRIMARY KEY (analysis_run_id, document_id),
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE CASCADE,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS findings (
    id              TEXT PRIMARY KEY,
    analysis_run_id TEXT NOT NULL,
    finding_type    TEXT NOT NULL,
    title           TEXT NOT NULL,
    description     TEXT NOT NULL,
    risk_level      TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    rationale       TEXT NOT NULL,
    confidence      REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    recommendation  TEXT NOT NULL DEFAULT '',
    analysis_method TEXT NOT NULL DEFAULT 'rule',
    sources_json    TEXT NOT NULL DEFAULT '[]',
    metadata_json   TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(analysis_run_id);
CREATE INDEX IF NOT EXISTS idx_findings_risk ON findings(risk_level);

CREATE TABLE IF NOT EXISTS missing_items (
    id               TEXT PRIMARY KEY,
    analysis_run_id  TEXT NOT NULL,
    item_kind        TEXT NOT NULL CHECK (item_kind IN ('info', 'document')),
    requirement_name TEXT NOT NULL,
    description      TEXT NOT NULL,
    risk_level       TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    rationale        TEXT NOT NULL,
    target_doc_type  TEXT,
    source_json      TEXT,
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_missing_run ON missing_items(analysis_run_id);

CREATE TABLE IF NOT EXISTS reports (
    id              TEXT PRIMARY KEY,
    analysis_run_id TEXT NOT NULL,
    file_path       TEXT NOT NULL,
    report_format   TEXT NOT NULL DEFAULT 'pdf',
    size_bytes      INTEGER NOT NULL DEFAULT 0 CHECK (size_bytes >= 0),
    sha256          TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE CASCADE
);
"""


_MIGRATION_V2_SQL = """
CREATE TABLE IF NOT EXISTS document_tables (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id   TEXT NOT NULL,
    page_index    INTEGER NOT NULL,
    table_index   INTEGER NOT NULL,
    title         TEXT NOT NULL DEFAULT '',
    headers_json  TEXT NOT NULL DEFAULT '[]',
    rows_json     TEXT NOT NULL DEFAULT '[]',
    source_json   TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    UNIQUE (document_id, page_index, table_index)
);
"""

_MIGRATIONS = (
    (1, "Temel şema: belgeler, sayfalar, varlıklar, analizler, bulgular, eksikler, raporlar", _MIGRATION_V1_SQL),
    (2, "Belge tabloları", _MIGRATION_V2_SQL),
)


def initialize_database(db_manager: DatabaseManager) -> int:
    """Veritabanı şemasını oluşturur veya mevcut şema sürümünü doğrular."""
    with db_manager.connection() as conn:
        for version, description, script in _MIGRATIONS:
            conn.executescript(script)
            existing = conn.execute(
                "SELECT version FROM schema_migrations WHERE version = ?;", (version,)
            ).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?);",
                    (version, description, utc_now_iso()),
                )
                logger.info("Veritabanı şeması v%s uygulandı.", version)
        row = conn.execute("SELECT MAX(version) AS version FROM schema_migrations;").fetchone()
        return int(row["version"]) if row and row["version"] is not None else 0


def list_tables(db_manager: DatabaseManager) -> list[str]:
    """Veritabanındaki kullanıcı tablolarının listesini döndürür."""
    with db_manager.connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
        return [str(r["name"]) for r in rows]
