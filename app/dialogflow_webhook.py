from app.config import DEFAULT_USER_ID
from app.mcp_client import McpError
from app.mongodb_mcp import MongoMcpUnavailable, extract_mcp_text, get_mongodb_mcp


def handle_dialogflow_webhook(payload):
    query_result = payload.get("queryResult", {})
    intent_name = (
        query_result.get("intent", {}).get("displayName")
        or query_result.get("action")
        or ""
    ).lower()
    parameters = query_result.get("parameters") or {}
    query_text = query_result.get("queryText", "")
    user_id = _session_user_id(payload.get("session")) or DEFAULT_USER_ID

    try:
        if _matches(intent_name, "log", "daily", "entry"):
            text = _log_daily_entry(user_id, parameters, query_text)
        elif _matches(intent_name, "week", "review", "summary", "trend"):
            text = _weekly_review(user_id)
        else:
            text = (
                "I can log a daily entry or generate a weekly review using "
                "MongoDB through the MongoDB MCP server."
            )
    except MongoMcpUnavailable as exc:
        text = f"MongoDB MCP is not configured: {exc}"
    except McpError as exc:
        text = f"MongoDB MCP request failed: {exc}"
    except Exception:
        text = "Sorry, I could not complete that MongoDB MCP action."

    return {
        "fulfillmentText": text,
        "source": "lifelog-mongodb-mcp",
    }


def _log_daily_entry(user_id, parameters, query_text):
    log_data = _log_data_from_parameters(parameters)
    if query_text and "notes" not in log_data:
        log_data["notes"] = query_text

    result = get_mongodb_mcp().insert_log(user_id, log_data)
    detail = extract_mcp_text(result)
    if detail:
        return f"Logged your entry through MongoDB MCP. {detail}"
    return "Logged your entry through MongoDB MCP."


def _weekly_review(user_id):
    result = get_mongodb_mcp().weekly_stats(user_id)
    text = extract_mcp_text(result)
    if text:
        return f"Here is your weekly MongoDB MCP review:\n{text}"
    return "I checked your weekly stats through MongoDB MCP, but no matching logs were found."


def _log_data_from_parameters(parameters):
    fields = {
        "sleep_hours": _number(parameters.get("sleep_hours") or parameters.get("sleep")),
        "energy": _number(parameters.get("energy")),
        "mood": _text(parameters.get("mood")),
        "exercise": _boolean(parameters.get("exercise")),
        "exercise_type": _text(parameters.get("exercise_type")),
        "water_litres": _number(parameters.get("water_litres") or parameters.get("water")),
        "notes": _text(parameters.get("notes")),
    }
    return {key: value for key, value in fields.items() if value is not None}


def _session_user_id(session):
    if not isinstance(session, str):
        return None
    marker = "/sessions/"
    if marker not in session:
        return None
    value = session.rsplit(marker, 1)[-1].strip()
    return value or None


def _matches(value, *needles):
    return any(needle in value for needle in needles)


def _text(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return None


def _number(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _boolean(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("true", "yes", "y", "1"):
            return True
        if normalized in ("false", "no", "n", "0"):
            return False
    return None
