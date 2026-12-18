from fastapi import HTTPException, Request
from app.auth.store import get_session
from app.core.config import settings
from app.core.migrations import connect
from datetime import datetime, timezone

def session_for(request: Request):
    return get_session(request.cookies.get(settings.auth_cookie_name))

def claim_owner(resource_type: str, resource_id: str):
    with connect() as db:
        row=db.execute("SELECT user_id FROM resource_ownership WHERE resource_type=? AND resource_id=?",(resource_type,resource_id)).fetchone()
        return row["user_id"] if row else None

def assign(resource_type: str, resource_id: str, user_id: str):
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO resource_ownership(resource_type,resource_id,user_id,created_at) VALUES(?,?,?,?)",(resource_type,resource_id,user_id,datetime.now(timezone.utc).isoformat()))

def require_owned(request: Request, resource_type: str, resource_id: str, *, allow_legacy_demo=True):
    session=session_for(request); owner=claim_owner(resource_type,resource_id)
    if owner:
        if not session or session["user_id"] != owner: raise HTTPException(403,{"code":"RESOURCE_FORBIDDEN","message":"This resource belongs to another workspace."})
    elif session:
        # Legacy synthetic rows have no owner and are read-only demo data.
        pass
    elif not allow_legacy_demo:
        raise HTTPException(401,{"code":"AUTH_REQUIRED","message":"Sign in is required for private resources."})
    return session
