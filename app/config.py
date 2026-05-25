import os
import secrets
from dotenv import load_dotenv

load_dotenv()

def _int_env(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "lifelog_db")
AGENT_TIMEOUT_SECONDS = _int_env("AGENT_TIMEOUT_SECONDS", 15)
VERTEX_SESSION_CACHE_MAX = _int_env("VERTEX_SESSION_CACHE_MAX", 256)
VERTEX_AGENT_ENGINE_QUERY_URL = os.getenv("VERTEX_AGENT_ENGINE_QUERY_URL", "").strip()
# MEDIUM-01: SECRET_KEY must be set via environment — no insecure fallback.
_secret_key = os.getenv("FLASK_SECRET_KEY", "").strip()
if not _secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is not set. "
        "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
    )
SECRET_KEY = _secret_key
DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "aeem").strip() or "aeem"
APP_USERNAME = os.getenv("APP_USERNAME", "").strip()
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
MAX_CONTENT_LENGTH = _int_env("MAX_CONTENT_LENGTH", 16384)
RATE_LIMIT_REQUESTS = _int_env("RATE_LIMIT_REQUESTS", 60)
RATE_LIMIT_WINDOW_SECONDS = _int_env("RATE_LIMIT_WINDOW_SECONDS", 60)

# HIGH-04: Comma-separated list of allowed origins for CORS validation.
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if o.strip()
]

# MEDIUM-04: Per-user daily log write limit.
MAX_LOGS_PER_USER_PER_DAY = _int_env("MAX_LOGS_PER_USER_PER_DAY", 10)
