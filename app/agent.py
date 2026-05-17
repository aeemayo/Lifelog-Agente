import requests
from app.config import (
    AGENT_BUILDER_KEY,
    AGENT_BUILDER_URL,
    AGENT_QUERY_FIELD,
    AGENT_SESSION_FIELD,
    AGENT_TIMEOUT_SECONDS,
)

def _extract_text(data):
    if isinstance(data, str):
        return data

    if not isinstance(data, dict):
        return None

    for key in ("reply", "text", "answer", "response", "message"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value

    candidates = [
        data.get("fulfillment_response", {}).get("messages", []),
        data.get("queryResult", {}).get("fulfillmentMessages", []),
        data.get("messages", []),
    ]
    for messages in candidates:
        if not isinstance(messages, list):
            continue
        parts = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            text = message.get("text")
            if isinstance(text, str):
                parts.append(text)
            elif isinstance(text, dict):
                parts.extend(item for item in text.get("text", []) if isinstance(item, str))
        if parts:
            return "\n".join(parts)

    return None

def send_message(user_id, message, session_id):
    if not AGENT_BUILDER_URL or not AGENT_BUILDER_KEY:
        return "Error: Agent Builder URL or Key is not configured."

    prefixed_message = f"[user_id: {user_id}]\n{message}"

    headers = {
        "Authorization": f"Bearer {AGENT_BUILDER_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        AGENT_QUERY_FIELD: prefixed_message,
        AGENT_SESSION_FIELD: session_id,
        "user_id": user_id
    }

    try:
        response = requests.post(
            AGENT_BUILDER_URL,
            json=payload,
            headers=headers,
            timeout=AGENT_TIMEOUT_SECONDS
        )
        response.raise_for_status()
        data = response.json()
        text = _extract_text(data)
        if text:
            return text
        return "Error: Unrecognised response format from agent."
        
    except requests.exceptions.Timeout:
        return "Agent connection error: Agent request timed out."
    except requests.exceptions.RequestException:
        return "Agent connection error: Unable to reach the agent service."
    except ValueError:
        return "Agent connection error: Agent returned invalid JSON."
