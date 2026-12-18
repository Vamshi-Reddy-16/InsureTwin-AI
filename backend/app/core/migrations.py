"""Small, idempotent SQLite migration layer used by the local prototype.

The application intentionally keeps its existing JSON repositories for policy and
claim payloads. These migrations add durable identity/ownership metadata without
rewriting those stable stores. DATABASE_URL is retained as the compatibility seam
for a future SQLAlchemy/Alembic migration when PostgreSQL is introduced.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from app.core.config import settings

SCHEMA_VERSION = 1

def database_path() -> Path:
    if settings.database_url.startswith("sqlite:///"):
        raw = settings.database_url.removeprefix("sqlite:///")
        path = Path(raw)
        return path if path.is_absolute() else Path(settings.document_storage_dir).parent / path.name
    return Path(settings.document_storage_dir).parent / "insuretwin.sqlite3"


def _legacy_database_path() -> Path:
    """Return the accidental double-runtime path used by earlier Phase 6 runs."""
    return Path(settings.document_storage_dir).parent / ".runtime" / "insuretwin.sqlite3"


def _import_legacy_identity_metadata(db: sqlite3.Connection) -> None:
    """Merge only identity metadata from the pre-fix split database.

    Existing document/policy data remains in the canonical document database;
    only users, sessions, consents and ownership rows are imported. The source
    file is never deleted and INSERT OR IGNORE makes this safe on every start.
    """
    legacy = _legacy_database_path()
    canonical = database_path()
    if not legacy.exists() or legacy.resolve() == canonical.resolve():
        return
    source = sqlite3.connect(legacy)
    source.row_factory = sqlite3.Row
    try:
        tables = {row["name"] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "users" in tables:
            for row in source.execute("SELECT user_id,display_name,email,password_hash,status,preferred_language,theme_preference,created_at,last_login_at,onboarding_complete FROM users"):
                db.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(row))
        if "sessions" in tables:
            for row in source.execute("SELECT session_id,user_id,token_hash,csrf_hash,created_at,expires_at,last_seen_at,revoked_at,user_agent,ip_hint FROM sessions"):
                db.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(row))
        if "consents" in tables:
            for row in source.execute("SELECT consent_id,user_id,purpose,scope,consent_version,granted_at,withdrawn_at FROM consents"):
                db.execute("INSERT OR IGNORE INTO consents VALUES (?,?,?,?,?,?,?)", tuple(row))
        if "resource_ownership" in tables:
            for row in source.execute("SELECT resource_type,resource_id,user_id,created_at FROM resource_ownership"):
                db.execute("INSERT OR IGNORE INTO resource_ownership VALUES (?,?,?,?)", tuple(row))
    finally:
        source.close()

def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def migrate() -> None:
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          user_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
          preferred_language TEXT NOT NULL DEFAULT 'en', theme_preference TEXT NOT NULL DEFAULT 'system',
          created_at TEXT NOT NULL, last_login_at TEXT, onboarding_complete INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS sessions (
          session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
          csrf_hash TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
          last_seen_at TEXT NOT NULL, revoked_at TEXT, user_agent TEXT, ip_hint TEXT,
          FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
        CREATE TABLE IF NOT EXISTS consents (
          consent_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, purpose TEXT NOT NULL,
          scope TEXT NOT NULL, consent_version TEXT NOT NULL, granted_at TEXT NOT NULL,
          withdrawn_at TEXT, FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_consents_user ON consents(user_id);
        CREATE TABLE IF NOT EXISTS resource_ownership (
          resource_type TEXT NOT NULL, resource_id TEXT NOT NULL, user_id TEXT NOT NULL,
          created_at TEXT NOT NULL, PRIMARY KEY(resource_type, resource_id),
          FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_ownership_user ON resource_ownership(user_id, resource_type);
        """)
        row = db.execute("SELECT 1 FROM schema_migrations WHERE version=?", (SCHEMA_VERSION,)).fetchone()
        if not row:
            from datetime import datetime, timezone
            db.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)", (SCHEMA_VERSION, datetime.now(timezone.utc).isoformat()))
        _import_legacy_identity_metadata(db)

migrate()
