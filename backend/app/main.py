import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.routes import router
from app.api.documents import router as document_router
from app.api.policy_intelligence import router as policy_intelligence_router
from app.api.ai import router as ai_router
from app.api.claims import router as claims_router
from app.api.auth import router as auth_router
from app.api.evaluation import router as evaluation_router
from app.core.config import settings
from app.core.migrations import migrate
from starlette.middleware.base import BaseHTTPMiddleware

logging.basicConfig(level=logging.INFO)
app = FastAPI(title=settings.app_name, version="2.0.0", description="Deterministic Phase 2 insurance simulation API")
migrate()
if settings.app_environment == "production" and settings.auth_secret == "development-only-change-me":
    raise RuntimeError("AUTH_SECRET must be replaced before production startup.")
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response=await call_next(request)
        response.headers.setdefault("X-Content-Type-Options","nosniff")
        response.headers.setdefault("X-Frame-Options","DENY")
        response.headers.setdefault("Referrer-Policy","same-origin")
        response.headers.setdefault("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
        return response
app.add_middleware(SecurityHeadersMiddleware)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": {"code": "REQUEST_VALIDATION_ERROR", "message": "Request validation failed.", "fields": exc.errors()}})

app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.cors_origins.split(",")], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router, prefix=settings.api_prefix)
app.include_router(document_router, prefix=settings.api_prefix)
app.include_router(policy_intelligence_router, prefix=settings.api_prefix)
app.include_router(ai_router, prefix=settings.api_prefix)
app.include_router(claims_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(evaluation_router, prefix=settings.api_prefix)

