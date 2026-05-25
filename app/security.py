import hmac
import re
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import g, jsonify, request


_rate_buckets = defaultdict(deque)
USER_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")


def init_security(app):
    @app.before_request
    def enforce_security():
        limited = _rate_limit(app)
        if limited:
            return limited

        origin_error = _validate_origin()
        if origin_error:
            return origin_error

        g.current_user_id = _resolve_public_user_id()

        if _requires_user_id() and not g.current_user_id:
            return jsonify({"error": "A valid user_id is required"}), 400

        if _is_admin_route():
            auth_error = _require_admin_basic_auth(app)
            if auth_error:
                return auth_error
            g.current_user_id = app.config["APP_USERNAME"]

    @app.after_request
    def set_security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "base-uri 'none'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


def _is_admin_route():
    return request.path == "/logs" or request.path.startswith("/logs/")


def _requires_user_id():
    if request.path == "/chat" and request.method == "POST":
        return True
    if request.path in ("/api/logs", "/api/insights") and request.method == "GET":
        return True
    return False


def _resolve_public_user_id():
    user_id = None

    if request.path == "/chat" and request.method == "POST":
        data = request.get_json(silent=True) or {}
        if isinstance(data, dict):
            user_id = data.get("user_id")
    elif request.path in ("/api/logs", "/api/insights") and request.method == "GET":
        user_id = request.args.get("user_id")

    if isinstance(user_id, str) and USER_ID_PATTERN.fullmatch(user_id):
        return user_id

    return None


def _require_admin_basic_auth(app):
    configured_username = app.config.get("APP_USERNAME")
    configured_password = app.config.get("APP_PASSWORD")
    if not configured_username or not configured_password:
        return jsonify({"error": "Admin authentication is not configured."}), 503

    auth = request.authorization
    if not auth:
        return _auth_challenge()

    username_ok = hmac.compare_digest(auth.username or "", configured_username)
    password_ok = hmac.compare_digest(auth.password or "", configured_password)
    if not username_ok or not password_ok:
        return _auth_challenge()

    return None


def _auth_challenge():
    response = jsonify({"error": "Authentication required"})
    response.status_code = 401
    response.headers["WWW-Authenticate"] = 'Basic realm="LifeLog Agent"'
    return response


def _validate_origin():
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None

    origin = request.headers.get("Origin")
    if not origin:
        return None

    expected = request.host_url.rstrip("/")
    parsed = urlparse(origin)
    origin_root = f"{parsed.scheme}://{parsed.netloc}"
    if origin_root != expected:
        return jsonify({"error": "Invalid request origin"}), 403
    return None


def _rate_limit(app):
    window = app.config.get("RATE_LIMIT_WINDOW_SECONDS", 60)
    max_requests = app.config.get("RATE_LIMIT_REQUESTS", 60)
    now = time.monotonic()
    key = request.remote_addr or "unknown"
    bucket = _rate_buckets[key]

    while bucket and now - bucket[0] > window:
        bucket.popleft()

    if len(bucket) >= max_requests:
        return jsonify({"error": "Too many requests"}), 429

    bucket.append(now)
    return None
