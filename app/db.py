from pymongo import MongoClient
from datetime import datetime, timedelta
from app.config import MONGODB_DB_NAME, MONGODB_URI

try:
    import certifi
except ImportError:
    certifi = None

_client = None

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
    db = get_db()
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    pipeline = [
        {"$match": {"user_id": user_id, "created_at": {"$gte": cutoff_date}}},
        {
            "$group": {
                "_id": None,
                "avg_sleep": {"$avg": "$sleep_hours"},
                "avg_energy": {"$avg": "$energy"},
                "exercise_days": {
                    "$sum": {"$cond": [{"$eq": ["$exercise", True]}, 1, 0]}
                },
                "moods": {"$push": "$mood"}
            }
        }
    ]
    
    results = list(db.logs.aggregate(pipeline))
    if not results:
        return {"avg_sleep": 0, "avg_energy": 0, "exercise_days": 0, "mood_frequency": {}}
        
    stats = results[0]
    moods = stats.get("moods", [])
    mood_freq = {}
    for m in moods:
        if m:
            mood_freq[m] = mood_freq.get(m, 0) + 1
            
    return {
        "avg_sleep": stats.get("avg_sleep", 0),
        "avg_energy": stats.get("avg_energy", 0),
        "exercise_days": stats.get("exercise_days", 0),
        "mood_frequency": mood_freq
    }
