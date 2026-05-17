from flask import current_app as app
from flask import request, jsonify, send_from_directory
from datetime import datetime
from app.config import DEFAULT_USER_ID
from app.agent import send_message
from app.db import get_logs, get_db, insert_log
from app.dialogflow_webhook import handle_dialogflow_webhook
from app.mongodb_mcp import MongoMcpUnavailable, get_mongodb_mcp

MAX_MESSAGE_LENGTH = 4000
MAX_SESSION_ID_LENGTH = 128
MAX_LOG_DAYS = 90
LOG_FIELDS = {
    "created_at",
    "sleep_hours",
    "mood",
    "energy",
    "exercise",
    "exercise_type",
    "water_litres",
    "notes",
    "tags",
}

def _current_user_id():
    return DEFAULT_USER_ID

def _parse_days(value):
    try:
        days = int(value)
    except (TypeError, ValueError):
        return 7
    return min(max(days, 1), MAX_LOG_DAYS)

def _parse_created_at(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None

def _serialize_log(log):
    result = dict(log)
    created_at = result.get("created_at")
    if isinstance(created_at, datetime):
        result["created_at"] = created_at.isoformat()
    return result

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Chat payload must be an object"}), 400

    message = data.get("message", "")
    session_id = data.get("session_id", "")
    
    if not isinstance(message, str) or not isinstance(session_id, str):
        return jsonify({"error": "message and session_id must be strings"}), 400

    message = message.strip()
    session_id = session_id.strip()

    if not message or not session_id:
        return jsonify({"error": "Missing message or session_id"}), 400

    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": "Message is too long"}), 400

    if len(session_id) > MAX_SESSION_ID_LENGTH:
        return jsonify({"error": "Session ID is too long"}), 400

    response_text = send_message(_current_user_id(), message, session_id)
    return jsonify({"response": response_text, "session_id": session_id})

@app.route("/logs", methods=["GET", "POST"])
def logs():
    user_id = _current_user_id()

    if request.method == "POST":
        data = request.get_json() or {}
        if not isinstance(data, dict):
            return jsonify({"error": "Log payload must be an object"}), 400

        log_data = {key: data[key] for key in LOG_FIELDS if key in data}
        if "created_at" in log_data:
            created_at = _parse_created_at(log_data["created_at"])
            if created_at is None:
                return jsonify({"error": "created_at must be an ISO timestamp"}), 400
            log_data["created_at"] = created_at

        inserted_id = insert_log(user_id, log_data)
        return jsonify({"id": str(inserted_id)}), 201

    days = _parse_days(request.args.get("days", 7))
    logs_data = get_logs(user_id, days)
    return jsonify({"logs": [_serialize_log(log) for log in logs_data]})

@app.route("/health", methods=["GET"])
def health():
    db_status = "error"
    try:
        db = get_db()
        db.command("ping")
        db_status = "connected"
    except Exception as e:
        print(f"Health check DB error: {e}")
        
    return jsonify({"status": "ok", "db": db_status})

@app.route("/mcp/health", methods=["GET"])
def mcp_health():
    try:
        status = get_mongodb_mcp().health()
        return jsonify({"status": "ok", "mongodb_mcp": status})
    except MongoMcpUnavailable as e:
        return jsonify({"status": "not_configured", "error": str(e)}), 503
    except Exception:
        return jsonify({"status": "error", "error": "MongoDB MCP is unreachable"}), 502

@app.route("/dialogflow/webhook", methods=["POST"])
def dialogflow_webhook():
    data = request.get_json() or {}
    if not isinstance(data, dict):
        return jsonify({"fulfillmentText": "Invalid webhook payload."}), 400
    return jsonify(handle_dialogflow_webhook(data))
