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
MONGODB_MCP_URL = os.getenv("MONGODB_MCP_URL", "").strip()
MONGODB_MCP_AUTHORIZATION = os.getenv("MONGODB_MCP_AUTHORIZATION", "").strip()
MONGODB_MCP_TIMEOUT_SECONDS = _int_env("MONGODB_MCP_TIMEOUT_SECONDS", 20)
AGENT_TIMEOUT_SECONDS = _int_env("AGENT_TIMEOUT_SECONDS", 15)
VERTEX_AGENT_ENGINE_QUERY_URL = os.getenv("VERTEX_AGENT_ENGINE_QUERY_URL", "").strip()
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "default-dev-secret-key")
DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "aeem").strip() or "aeem"
