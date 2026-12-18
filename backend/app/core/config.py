from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

class Settings(BaseSettings):
    app_name: str = "InsureTwin AI API"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 3072
    gemini_timeout_seconds: float = 90.0
    gemini_max_retries: int = 2
    agent_max_tool_calls: int = 6
    agent_max_history: int = 12
    agent_max_retrieval_results: int = 5
    document_storage_dir: str = ".runtime/documents"
    document_max_size_bytes: int = 10 * 1024 * 1024
    document_max_pages: int = 100
    # The database filename is resolved beside the private document directory
    # for local SQLite. This keeps document and auth/ownership metadata in one
    # database regardless of the process working directory.
    database_url: str = "sqlite://insuretwin.sqlite3"
    app_environment: str = "development"
    auth_cookie_name: str = "insuretwin_session"
    auth_cookie_secure: bool = False
    auth_session_hours: int = 24
    auth_csrf_cookie_name: str = "insuretwin_csrf"
    auth_rate_limit_attempts: int = 8
    auth_rate_limit_window_seconds: int = 900
    auth_secret: str = "development-only-change-me"
    max_request_body_bytes: int = 25 * 1024 * 1024
    # Resolve the secret file from the backend package location, not cwd. This
    # keeps CLI, pytest, uvicorn and imported-app execution consistent.
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

settings = Settings()

