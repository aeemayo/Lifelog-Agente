import os
from dotenv import load_dotenv

load_dotenv()

def _int_env(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "lifelog_db")
AGENT_BUILDER_URL = os.getenv("AGENT_BUILDER_URL")
AGENT_BUILDER_KEY = os.getenv("AGENT_BUILDER_KEY")
AGENT_QUERY_FIELD = os.getenv("AGENT_QUERY_FIELD", "query").strip() or "query"
AGENT_SESSION_FIELD = os.getenv("AGENT_SESSION_FIELD", "session_id").strip() or "session_id"
AGENT_TIMEOUT_SECONDS = _int_env("AGENT_TIMEOUT_SECONDS", 15)
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "default-dev-secret-key")
DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "aeem").strip() or "aeem"
