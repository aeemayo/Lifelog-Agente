import requests
from app.config import (
    AGENT_BUILDER_KEY,
    AGENT_BUILDER_URL,
    AGENT_TIMEOUT_SECONDS,
    DIALOGFLOW_LANGUAGE_CODE,
    DIALOGFLOW_PROJECT_ID,
)

try:
    import google.auth
    from google.auth.exceptions import GoogleAuthError, TransportError
    from google.auth.transport.requests import Request as GoogleAuthRequest
except ImportError:
    google = None
    GoogleAuthError = None
    TransportError = None
    GoogleAuthRequest = None

_DIALOGFLOW_SCOPE = "https://www.googleapis.com/auth/dialogflow"
_DIALOGFLOW_API_ROOT = "https://dialogflow.googleapis.com/v2"
_MAX_ERROR_DETAIL_LENGTH = 240

def _extract_text(data):
    if isinstance(data, str):
        return data

    if not isinstance(data, dict):
        return None

    for key in ("reply", "text", "answer", "response", "message"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value

    query_result = data.get("queryResult", {})
    fulfillment_text = query_result.get("fulfillmentText")
    if isinstance(fulfillment_text, str) and fulfillment_text.strip():
        return fulfillment_text

    candidates = [
        data.get("fulfillment_response", {}).get("messages", []),
        query_result.get("fulfillmentMessages", []),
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

def _dialogflow_url(session_id):
    if AGENT_BUILDER_URL:
        if "{session_id}" in AGENT_BUILDER_URL:
            return AGENT_BUILDER_URL.format(session_id=session_id)
        if "/sessions/" in AGENT_BUILDER_URL and AGENT_BUILDER_URL.endswith(":detectIntent"):
            before_sessions, _ = AGENT_BUILDER_URL.split("/sessions/", 1)
            return f"{before_sessions}/sessions/{session_id}:detectIntent"
        return AGENT_BUILDER_URL

    if not DIALOGFLOW_PROJECT_ID:
        return None

    return (
        f"{_DIALOGFLOW_API_ROOT}/projects/{DIALOGFLOW_PROJECT_ID}"
        f"/agent/sessions/{session_id}:detectIntent"
    )

def _dialogflow_headers():
    headers = {"Content-Type": "application/json"}

    if AGENT_BUILDER_KEY:
        headers["Authorization"] = f"Bearer {AGENT_BUILDER_KEY}"
        return headers, None

    if google is None or GoogleAuthRequest is None:
        return None, "Error: google-auth is not installed. Run pip install -r requirements.txt."

    try:
        credentials, _ = google.auth.default(scopes=[_DIALOGFLOW_SCOPE])
        credentials.refresh(GoogleAuthRequest())
    except TransportError as e:
        print(f"Dialogflow credential refresh transport error: {e}")
        return None, "Error: Could not reach Google OAuth to refresh Dialogflow credentials."
    except GoogleAuthError as e:
        print(f"Dialogflow credential error: {e}")
        return None, (
            "Error: Dialogflow credentials are not configured. "
            "Set GOOGLE_APPLICATION_CREDENTIALS to a service-account JSON file."
        )
    except Exception as e:
        print(f"Unexpected Dialogflow credential error: {e}")
        return None, "Error: Could not load Dialogflow credentials."

    headers["Authorization"] = f"Bearer {credentials.token}"
    return headers, None

def _dialogflow_payload(user_id, message):
    prefixed_message = f"[user_id: {user_id}]\n{message}"
    return {
        "queryInput": {
            "text": {
                "text": prefixed_message,
                "languageCode": DIALOGFLOW_LANGUAGE_CODE
            }
        }
    }

def send_message(user_id, message, session_id):
    url = _dialogflow_url(session_id)
    if not url:
        return "Error: DIALOGFLOW_PROJECT_ID or AGENT_BUILDER_URL is not configured."

    headers, error = _dialogflow_headers()
    if error:
        return error

    payload = _dialogflow_payload(user_id, message)

    try:
        response = requests.post(
            url,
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
    except requests.exceptions.HTTPError as e:
        return _http_error_message(e.response)
    except requests.exceptions.RequestException as e:
        print(f"Dialogflow connection error: {e}")
        return "Agent connection error: Unable to reach the agent service."
    except ValueError:
        return "Agent connection error: Agent returned invalid JSON."


def _http_error_message(response):
    if response is None:
        return "Agent connection error: Dialogflow returned an HTTP error."

    detail = ""
    try:
        payload = response.json()
        detail = payload.get("error", {}).get("message", "")
    except ValueError:
        detail = response.text.strip()

    if detail:
        detail = " ".join(detail.split())[:_MAX_ERROR_DETAIL_LENGTH]
        return f"Agent connection error: Dialogflow returned {response.status_code}: {detail}"

    return f"Agent connection error: Dialogflow returned HTTP {response.status_code}."
