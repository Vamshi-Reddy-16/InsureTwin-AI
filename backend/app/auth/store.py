from __future__ import annotations
import hashlib, secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from app.core.config import settings
from app.core.migrations import connect, migrate

hasher = PasswordHasher()

def now(): return datetime.now(timezone.utc)
def iso(value): return value.isoformat()
def digest(value: str) -> str: return hashlib.sha256(value.encode()).hexdigest()

def public_user(row):
    return {"user_id": row["user_id"], "display_name": row["display_name"], "email": row["email"], "status": row["status"], "preferred_language": row["preferred_language"], "theme_preference": row["theme_preference"], "created_at": row["created_at"], "last_login_at": row["last_login_at"], "onboarding_complete": bool(row["onboarding_complete"])}

def create_user(display_name: str, email: str, password: str):
    user_id = f"user-{uuid4().hex[:16]}"
    with connect() as db:
        db.execute("INSERT INTO users(user_id,display_name,email,password_hash,created_at) VALUES(?,?,?,?,?)", (user_id, display_name.strip(), email.strip().casefold(), hasher.hash(password), iso(now())))
        return public_user(db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone())

def get_user(user_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE user_id=? AND status='active'", (user_id,)).fetchone()
        return public_user(row) if row else None

def get_user_by_email(email: str):
    with connect() as db:
        return db.execute("SELECT * FROM users WHERE email=?", (email.strip().casefold(),)).fetchone()

def verify_login(email: str, password: str):
    row = get_user_by_email(email)
    if not row:
        return None
    try: hasher.verify(row["password_hash"], password)
    except (VerifyMismatchError, VerificationError): return None
    with connect() as db:
        db.execute("UPDATE users SET last_login_at=? WHERE user_id=?", (iso(now()), row["user_id"]))
        return public_user(db.execute("SELECT * FROM users WHERE user_id=?", (row["user_id"],)).fetchone())

def create_session(user_id: str, user_agent: str | None = None, ip_hint: str | None = None):
    token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    created, expires = now(), now() + timedelta(hours=settings.auth_session_hours)
    session_id = f"session-{uuid4().hex[:16]}"
    with connect() as db:
        db.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?,?,?,?,?)", (session_id,user_id,digest(token),digest(csrf),iso(created),iso(expires),iso(created),None,user_agent,ip_hint))
    return session_id, token, csrf, expires

def get_session(token: str | None):
    if not token: return None
    with connect() as db:
        row = db.execute("SELECT s.*,u.* FROM sessions s JOIN users u ON u.user_id=s.user_id WHERE s.token_hash=? AND s.revoked_at IS NULL", (digest(token),)).fetchone()
        if not row or datetime.fromisoformat(row["expires_at"]) <= now() or row["status"] != "active": return None
        db.execute("UPDATE sessions SET last_seen_at=? WHERE session_id=?", (iso(now()),row["session_id"]))
        return row

def csrf_valid(row, csrf: str | None):
    return bool(csrf) and secrets.compare_digest(row["csrf_hash"], digest(csrf))

def revoke_session(session_id: str, user_id: str):
    with connect() as db: db.execute("UPDATE sessions SET revoked_at=? WHERE session_id=? AND user_id=?", (iso(now()),session_id,user_id))

def list_sessions(user_id: str):
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT session_id,created_at,last_seen_at,expires_at,revoked_at,user_agent FROM sessions WHERE user_id=? ORDER BY created_at DESC", (user_id,)).fetchall()]

def update_password(user_id: str, password: str):
    with connect() as db: db.execute("UPDATE users SET password_hash=? WHERE user_id=?", (hasher.hash(password), user_id))

def update_preferences(user_id: str, **values):
    allowed={"display_name","preferred_language","theme_preference","onboarding_complete"}; values={k:v for k,v in values.items() if k in allowed}
    if not values: return
    with connect() as db: db.execute("UPDATE users SET " + ",".join(f"{k}=?" for k in values) + " WHERE user_id=?", (*values.values(), user_id))

def delete_user(user_id: str):
    with connect() as db:
        owned=[row["resource_id"] for row in db.execute("SELECT resource_id FROM resource_ownership WHERE user_id=? AND resource_type='document'",(user_id,)).fetchall()]
        for document_id in owned:
            row=db.execute("SELECT file_path FROM documents WHERE document_id=?",(document_id,)).fetchone()
            if row and row["file_path"]:
                from pathlib import Path
                Path(row["file_path"]).unlink(missing_ok=True)
            db.execute("UPDATE documents SET status='deleted' WHERE document_id=?",(document_id,))
        db.execute("UPDATE claim_cases SET deleted=1 WHERE claim_id IN (SELECT resource_id FROM resource_ownership WHERE user_id=? AND resource_type='claim')",(user_id,))
        db.execute("DELETE FROM users WHERE user_id=?", (user_id,))
