from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, ConfigDict, field_validator
from app.auth import store
from app.auth.dependencies import current_session, require_csrf
from app.core.config import settings
import time
_attempts: dict[str,list[float]]={}
def rate_limited(key: str):
    now=time.time(); recent=[x for x in _attempts.get(key,[]) if now-x < settings.auth_rate_limit_window_seconds]; _attempts[key]=recent
    if len(recent)>=settings.auth_rate_limit_attempts: raise HTTPException(429,{"code":"AUTH_RATE_LIMITED","message":"Too many authentication attempts. Try again later."})
    recent.append(now)

router=APIRouter(prefix="/v1/auth", tags=["authentication"])
def normalize_email(value: str) -> str:
    value=value.strip().casefold()
    if "@" not in value or value.startswith("@") or value.endswith("@"): raise ValueError("Enter a valid email address.")
    return value
class Register(BaseModel):
    display_name: str=Field(min_length=1,max_length=100)
    email: str
    password: str=Field(min_length=12,max_length=256)
    _email=field_validator("email")(normalize_email)
class Login(BaseModel):
    email: str; password: str=Field(min_length=1,max_length=256)
    _email=field_validator("email")(normalize_email)
class PasswordChange(BaseModel): current_password: str; new_password: str=Field(min_length=12,max_length=256)
class Preferences(BaseModel):
    model_config=ConfigDict(extra="forbid")
    display_name: str|None=None; preferred_language: str|None=None; theme_preference: str|None=None; onboarding_complete: bool|None=None

def set_cookies(response, token, csrf, expires):
    secure=settings.auth_cookie_secure or settings.app_environment=="production"
    response.set_cookie(settings.auth_cookie_name,token,httponly=True,secure=secure,samesite="lax",expires=expires)
    response.set_cookie(settings.auth_csrf_cookie_name,csrf,httponly=False,secure=secure,samesite="lax",expires=expires)

@router.post("/register", status_code=201)
def register(body:Register, response:Response, request:Request):
    if store.get_user_by_email(body.email): raise HTTPException(409,{"code":"ACCOUNT_EXISTS","message":"An account with these details already exists."})
    user=store.create_user(body.display_name,body.email,body.password)
    sid,token,csrf,expires=store.create_session(user["user_id"],request.headers.get("user-agent"),request.client.host if request.client else None)
    set_cookies(response,token,csrf,expires)
    return {"user":user,"csrf_token":csrf,"session_id":sid}

@router.post("/login")
def login(body:Login,response:Response,request:Request):
    rate_limited((request.client.host if request.client else "unknown")+":"+body.email)
    user=store.verify_login(body.email,body.password)
    if not user: raise HTTPException(401,{"code":"INVALID_CREDENTIALS","message":"Email or password is incorrect."})
    sid,token,csrf,expires=store.create_session(user["user_id"],request.headers.get("user-agent"),request.client.host if request.client else None); set_cookies(response,token,csrf,expires)
    return {"user":user,"csrf_token":csrf,"session_id":sid}

@router.post("/logout")
def logout(request:Request,response:Response, session=Depends(current_session)):
    require_csrf(request,session)
    store.revoke_session(session["session_id"],session["user_id"]); response.delete_cookie(settings.auth_cookie_name); response.delete_cookie(settings.auth_csrf_cookie_name); return {"ok":True}

@router.get("/me")
def me(session=Depends(current_session)): return {"user":store.public_user(session),"csrf_token":None}

@router.get("/sessions")
def sessions(session=Depends(current_session)): return {"sessions":store.list_sessions(session["user_id"])}

@router.delete("/sessions/{session_id}")
def revoke(session_id:str,request:Request,session=Depends(current_session)):
    require_csrf(request,session); store.revoke_session(session_id,session["user_id"]); return {"ok":True}

@router.post("/change-password")
def change_password(body:PasswordChange,request:Request,response:Response,session=Depends(current_session)):
    require_csrf(request,session)
    if not store.verify_login(session["email"],body.current_password): raise HTTPException(400,{"code":"PASSWORD_INVALID","message":"Current password is incorrect."})
    store.update_password(session["user_id"],body.new_password); store.revoke_session(session["session_id"],session["user_id"])
    sid,token,csrf,expires=store.create_session(session["user_id"],request.headers.get("user-agent"),request.client.host if request.client else None); set_cookies(response,token,csrf,expires); return {"ok":True,"csrf_token":csrf,"session_id":sid}

@router.patch("/preferences")
def preferences(body:Preferences,request:Request,session=Depends(current_session)):
    require_csrf(request,session); store.update_preferences(session["user_id"],**body.model_dump(exclude_none=True)); return {"user":store.get_user(session["user_id"])}

@router.delete("/account")
def delete_account(request:Request,response:Response,session=Depends(current_session)):
    require_csrf(request,session); store.delete_user(session["user_id"]); response.delete_cookie(settings.auth_cookie_name); response.delete_cookie(settings.auth_csrf_cookie_name); return {"ok":True}

@router.get("/dashboard")
def dashboard(session=Depends(current_session)):
    from app.core.migrations import connect
    with connect() as db:
        resources=db.execute("SELECT resource_type, COUNT(*) AS count FROM resource_ownership WHERE user_id=? GROUP BY resource_type",(session["user_id"],)).fetchall()
        consents=db.execute("SELECT purpose,scope,consent_version,granted_at,withdrawn_at FROM consents WHERE user_id=? ORDER BY granted_at DESC",(session["user_id"],)).fetchall()
    return {"counts":{row["resource_type"]:row["count"] for row in resources},"consents":[dict(row) for row in consents],"synthetic_demo":{"available":True,"label":"Fictional demonstration data; not part of this workspace."}}

@router.get("/export")
def export_account(session=Depends(current_session)):
    from app.core.migrations import connect
    with connect() as db:
        owned=[dict(row) for row in db.execute("SELECT resource_type,resource_id,created_at FROM resource_ownership WHERE user_id=?",(session["user_id"],)).fetchall()]
        consents=[dict(row) for row in db.execute("SELECT purpose,scope,consent_version,granted_at,withdrawn_at FROM consents WHERE user_id=?",(session["user_id"],)).fetchall()]
    return {"export_version":"phase6-v1","user":store.public_user(session),"owned_resources":owned,"consents":consents}

class Consent(BaseModel):
    purpose: str=Field(min_length=1,max_length=80); scope: str=Field(min_length=1,max_length=120); consent_version: str=Field(min_length=1,max_length=40)
@router.post("/consents")
def grant_consent(body:Consent,request:Request,session=Depends(current_session)):
    require_csrf(request,session)
    from uuid import uuid4
    from app.core.migrations import connect
    with connect() as db:
        db.execute("INSERT INTO consents VALUES(?,?,?,?,?,?,?)",(f"consent-{uuid4().hex[:16]}",session["user_id"],body.purpose,body.scope,body.consent_version,store.iso(store.now()),None))
    return {"ok":True,"purpose":body.purpose,"scope":body.scope}
