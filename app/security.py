import hmac
import re
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import g, jsonify, request, session

from app.config import ALLOWED_ORIGINS

_rate_buckets = defaultdict(deque)
_admin_failures = defaultdict(list)
USER_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")

_ADMIN_LOCKOUT_ATTEMPTS = 5
_ADMIN_LOCKOUT_WINDOW = 300  # 5 minutes
_RATE_BUCKET_PRUNE_INTERVAL = 300
_last_prune_time = 0.0


def init_security(app):
    @app.before_request
    def enforce_security():
        limited = _rate_limit(app)
        if limited:
            return limited

        origin_error = _validate_origin()
        if origin_error:
            return origin_error

        # HIGH-03: Reject state-mutating requests without application/json
        content_type_error = _enforce_json_content_type()
        if content_type_error:
            return content_type_error

        g.current_user_id = _resolve_public_user_id()

        if _requires_user_id() and not g.current_user_id:
            return jsonify({"error": "A valid user_id is required"}), 400

        # CRITICAL-02: Bind user_id to server session to prevent impersonation
        session_error = _enforce_session_user_binding()
        if session_error:
            return session_error

        if _is_admin_route():
            lockout_error = _check_admin_lockout()
            if lockout_error:
                return lockout_error
            auth_error = _require_admin_basic_auth(app)
            if auth_error:
                _record_admin_failure()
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
        # LOW-02: Always set HSTS — Cloud Run terminates TLS at the LB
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


# CRITICAL-02: Once a user_id is bound to a session, reject mismatches.
def _enforce_session_user_binding():
    user_id = g.get("current_user_id")
    if not user_id:
        return None
    bound_id = session.get("bound_user_id")
    if bound_id is None:
        session["bound_user_id"] = user_id
        return None
    if bound_id != user_id:
        return jsonify({"error": "Session user mismatch. Please refresh and log in again."}), 403
    return None


# HIGH-03: Only accept application/json on POST endpoints.
def _enforce_json_content_type():
    if request.method != "POST":
        return None
    if request.path in ("/", "/health"):
        return None
    content_type = request.content_type or ""
    if "application/json" not in content_type:
        return jsonify({"error": "Content-Type must be application/json"}), 415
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


# HIGH-01: Dedicated brute-force protection for admin endpoint
def _check_admin_lockout():
    key = request.remote_addr or "unknown"
    now = time.monotonic()
    _admin_failures[key] = [t for t in _admin_failures[key] if now - t < _ADMIN_LOCKOUT_WINDOW]
    if len(_admin_failures[key]) >= _ADMIN_LOCKOUT_ATTEMPTS:
        return jsonify({"error": "Too many failed login attempts. Try again later."}), 429
    return None


def _record_admin_failure():
    key = request.remote_addr or "unknown"
    _admin_failures[key].append(time.monotonic())


# HIGH-04: Validate Origin against an explicit allowlist.
def _validate_origin():
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None

    origin = request.headers.get("Origin")
    if not origin:
        return None

    parsed = urlparse(origin)
    origin_root = f"{parsed.scheme}://{parsed.netloc}"

    if ALLOWED_ORIGINS:
        if origin_root not in ALLOWED_ORIGINS:
            return jsonify({"error": "Invalid request origin"}), 403
    else:
        expected = request.host_url.rstrip("/")
        if origin_root != expected:
            return jsonify({"error": "Invalid request origin"}), 403

    return None


# HIGH-02: Rate limiter with periodic pruning.
def _rate_limit(app):
    global _last_prune_time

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

    # Periodically prune stale keys to prevent unbounded memory growth
    if now - _last_prune_time > _RATE_BUCKET_PRUNE_INTERVAL:
        _last_prune_time = now
        stale_keys = [k for k, v in _rate_buckets.items() if not v or now - v[-1] > window]
        for k in stale_keys:
            del _rate_buckets[k]
        stale_admin = [k for k, v in _admin_failures.items() if not v]
        for k in stale_admin:
            del _admin_failures[k]

    return None
