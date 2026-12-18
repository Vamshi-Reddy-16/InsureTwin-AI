from fastapi import Cookie, Header, HTTPException, Request
from app.auth.store import get_session, csrf_valid
from app.core.config import settings

def current_session(request: Request):
    row = get_session(request.cookies.get(settings.auth_cookie_name))
    if not row: raise HTTPException(status_code=401, detail={"code":"AUTH_REQUIRED","message":"Sign in is required."})
    return row

def require_csrf(request: Request, session):
    if request.method in {"GET","HEAD","OPTIONS"}: return
    if not csrf_valid(session, request.headers.get("X-CSRF-Token")):
        raise HTTPException(status_code=403, detail={"code":"CSRF_INVALID","message":"A valid CSRF token is required."})
