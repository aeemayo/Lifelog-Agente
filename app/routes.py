from flask import current_app as app
from flask import g, request, jsonify, send_from_directory, session
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from app.agent import send_message
from app.db import aggregate_logs, get_insight_logs, get_logs, get_db, insert_log

MAX_MESSAGE_LENGTH = 4000
MAX_LOG_DAYS = 90
MAX_NOTES_LENGTH = 2000
MAX_TAGS = 10
MAX_TAG_LENGTH = 40
MOODS = {"focused", "anxious", "tired", "happy", "neutral", "stressed", "calm", "sad"}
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
    return g.current_user_id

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

def _server_session_id():
    if "chat_session_id" not in session:
        session["chat_session_id"] = token_urlsafe(32)
    return session["chat_session_id"]

def _validate_number(data, key, minimum, maximum):
    if key not in data:
        return None, None
    try:
        value = float(data[key])
    except (TypeError, ValueError):
        return None, f"{key} must be numeric"
    if value < minimum or value > maximum:
        return None, f"{key} must be between {minimum} and {maximum}"
    return value, None

def _validate_boolean(data, key):
    if key not in data:
        return None, None
    if isinstance(data[key], bool):
        return data[key], None
    return None, f"{key} must be true or false"

def _validate_text(data, key, max_length):
    if key not in data:
        return None, None
    if not isinstance(data[key], str):
        return None, f"{key} must be a string"
    value = data[key].strip()
    if len(value) > max_length:
        return None, f"{key} is too long"
    return value, None

def _validate_log_payload(data):
    unknown = set(data) - LOG_FIELDS
    if unknown:
        return None, f"Unknown fields: {', '.join(sorted(unknown))}"

    log_data = {}

    for key, minimum, maximum in (
        ("sleep_hours", 0, 24),
        ("energy", 1, 10),
        ("water_litres", 0, 20),
    ):
        value, error = _validate_number(data, key, minimum, maximum)
        if error:
            return None, error
        if value is not None:
            log_data[key] = value

    value, error = _validate_boolean(data, "exercise")
    if error:
        return None, error
    if value is not None:
        log_data["exercise"] = value

    mood, error = _validate_text(data, "mood", 40)
    if error:
        return None, error
    if mood:
        normalized = mood.lower()
        if normalized not in MOODS:
            return None, "mood is not supported"
        log_data["mood"] = normalized

    for key in ("exercise_type", "notes"):
        max_length = 80 if key == "exercise_type" else MAX_NOTES_LENGTH
        value, error = _validate_text(data, key, max_length)
        if error:
            return None, error
        if value:
            log_data[key] = value

    if "tags" in data:
        tags = data["tags"]
        if not isinstance(tags, list) or len(tags) > MAX_TAGS:
            return None, "tags must be a short list"
        clean_tags = []
        for tag in tags:
            if not isinstance(tag, str):
                return None, "tags must be strings"
            tag = tag.strip()
            if not tag or len(tag) > MAX_TAG_LENGTH:
                return None, "tag is invalid"
            clean_tags.append(tag)
        log_data["tags"] = clean_tags

    if "created_at" in data:
        created_at = _parse_created_at(data["created_at"])
        if created_at is None:
            return None, "created_at must be an ISO timestamp"
        if created_at.tzinfo is not None:
            created_at = created_at.astimezone().replace(tzinfo=None)
        if created_at > datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=5):
            return None, "created_at cannot be in the future"
        log_data["created_at"] = created_at

    if not log_data:
        return None, "Log payload must include at least one valid field"

    return log_data, None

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
    
    if not isinstance(message, str):
        return jsonify({"error": "message must be a string"}), 400

    message = message.strip()

    if not message:
        return jsonify({"error": "Missing message"}), 400

    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": "Message is too long"}), 400

    session_id = _server_session_id()
    response_text = send_message(_current_user_id(), message, session_id)
    # LOW-01: Do not expose session_id in the response body
    return jsonify({"response": response_text})

@app.route("/logs", methods=["GET", "POST"])
def logs():
    user_id = _current_user_id()

    if request.method == "POST":
        data = request.get_json() or {}
        if not isinstance(data, dict):
            return jsonify({"error": "Log payload must be an object"}), 400

        log_data, error = _validate_log_payload(data)
        if error:
            return jsonify({"error": error}), 400

        try:
            inserted_id = insert_log(user_id, log_data)
        except ValueError as e:
            # MEDIUM-04: Daily per-user log limit exceeded
            return jsonify({"error": str(e)}), 429
        except Exception:
            app.logger.warning("Log insert failed")
            return jsonify({"error": "Log storage is unavailable"}), 503
        return jsonify({"id": str(inserted_id)}), 201

    days = _parse_days(request.args.get("days", 7))
    try:
        logs_data = get_logs(user_id, days)
    except Exception:
        app.logger.warning("Log read failed")
        return jsonify({"error": "Log storage is unavailable"}), 503
    return jsonify({"logs": [_serialize_log(log) for log in logs_data]})

@app.route("/api/logs", methods=["GET"])
def public_logs():
    limit = _parse_days(request.args.get("limit", 50))
    try:
        logs_data = get_logs(_current_user_id(), days=None, limit=limit)
    except Exception:
        app.logger.warning("Public log read failed")
        return jsonify({"error": "Log storage is unavailable"}), 503
    return jsonify({"logs": [_serialize_log(log) for log in logs_data]})

@app.route("/api/insights", methods=["GET"])
def public_insights():
    days = _parse_days(request.args.get("days", 7))
    try:
        stats = aggregate_logs(_current_user_id(), days)
        logs_data = get_insight_logs(_current_user_id(), days=days, limit=500)
    except Exception:
        app.logger.warning("Public insight read failed")
        return jsonify({"error": "Insight data is unavailable"}), 503

    latest_log = _serialize_log(logs_data[0]) if logs_data else None
    return jsonify({
        "days": days,
        "log_count": len(logs_data),
        "latest_log": latest_log,
        "stats": stats,
    })

@app.route("/health", methods=["GET"])
def health():
    db_status = "unavailable"
    try:
        db = get_db()
        db.command("ping")
        db_status = "connected"
    except Exception:
        app.logger.warning("Health check DB ping failed")
        
    return jsonify({"status": "ok", "db": db_status})
