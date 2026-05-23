from pymongo import MongoClient
from datetime import datetime, timedelta
from app.config import MONGODB_DB_NAME, MONGODB_URI

try:
    import certifi
except ImportError:
    certifi = None

_client = None
MAX_INSIGHT_LOGS = 500

def get_db():
    global _client
    if _client is None:
        if not MONGODB_URI:
            raise ValueError("MONGODB_URI is not set")
        options = {"serverSelectionTimeoutMS": 5000}
        if certifi is not None:
            options["tlsCAFile"] = certifi.where()
        _client = MongoClient(MONGODB_URI, **options)
    return _client[MONGODB_DB_NAME]

def insert_log(user_id, log_data):
    db = get_db()
    document = dict(log_data)
    document["user_id"] = user_id
    if "created_at" not in document:
        document["created_at"] = datetime.utcnow()
    if "date" not in document:
        document["date"] = document["created_at"].strftime("%Y-%m-%d")
    result = db.logs.insert_one(document)
    return result.inserted_id

def get_logs(user_id, days=7, limit=50):
    db = get_db()
    query = {"user_id": user_id}
    if days is not None:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        cutoff_day = cutoff_date.strftime("%Y-%m-%d")
        cutoff_iso = cutoff_date.isoformat()
        query["$or"] = [
            {"date": {"$gte": cutoff_day}},
            {"created_at": {"$gte": cutoff_date}},
            {"created_at": {"$gte": cutoff_iso}},
        ]
    logs = list(db.logs.find(query, {"_id": 0}))
    logs.sort(key=_log_sort_key, reverse=True)
    return logs[:limit]

def _log_sort_key(log):
    for key in ("date", "created_at"):
        value = log.get(key)
        parsed = _parse_sort_datetime(value)
        if parsed is not None:
            return parsed
    return datetime.min

def _parse_sort_datetime(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            try:
                return datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                return None
    return None

def get_goals(user_id):
    db = get_db()
    return list(db.goals.find({"user_id": user_id}, {"_id": 0}))

def get_cached_insight(user_id, week):
    db = get_db()
    return db.insights.find_one({"user_id": user_id, "week": week}, {"_id": 0})

def save_insight(user_id, week, data):
    db = get_db()
    document = dict(data)
    document["user_id"] = user_id
    document["week"] = week
    document["generated_at"] = datetime.utcnow()
    
    db.insights.update_one(
        {"user_id": user_id, "week": week},
        {"$set": document},
        upsert=True
    )

def aggregate_logs(user_id, days=7):
    logs = _recent_logs_for_insights(user_id, days)
    if not logs:
        return {"avg_sleep": 0, "avg_energy": 0, "exercise_days": 0, "mood_frequency": {}}

    sleep_values = [_number_value(_first_present(log, "sleep_hours", "sleep", "hours_slept")) for log in logs]
    energy_values = [_number_value(_first_present(log, "energy", "energy_level")) for log in logs]
    sleep_values = [value for value in sleep_values if value is not None]
    energy_values = [value for value in energy_values if value is not None]
    moods = [log.get("mood") for log in logs]
    mood_freq = {}
    for mood in moods:
        if mood:
            mood_freq[mood] = mood_freq.get(mood, 0) + 1

    return {
        "avg_sleep": _average(sleep_values),
        "avg_energy": _average(energy_values),
        "exercise_days": sum(1 for log in logs if _truthy_value(log.get("exercise"))),
        "mood_frequency": mood_freq,
    }

def get_insight_logs(user_id, days=7, limit=MAX_INSIGHT_LOGS):
    return _recent_logs_for_insights(user_id, days)[:limit]

def _recent_logs_for_insights(user_id, days):
    logs = get_logs(user_id, days=None, limit=MAX_INSIGHT_LOGS)
    cutoff = datetime.utcnow() - timedelta(days=days)
    dated_logs = []
    undated_logs = []

    for log in logs:
        parsed = _log_sort_key(log)
        if parsed == datetime.min:
            undated_logs.append(log)
        elif parsed >= cutoff:
            dated_logs.append(log)

    return dated_logs or undated_logs

def _first_present(log, *keys):
    for key in keys:
        value = log.get(key)
        if value is not None:
            return value
    return None

def _number_value(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _truthy_value(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1", "done"}
    if isinstance(value, (int, float)):
        return value == 1
    return False

def _average(values):
    if not values:
        return 0
    return sum(values) / len(values)
