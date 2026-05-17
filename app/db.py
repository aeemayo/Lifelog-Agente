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
    result = db.logs.insert_one(document)
    return result.inserted_id

def get_logs(user_id, days=7):
    db = get_db()
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    logs = list(db.logs.find(
        {"user_id": user_id, "created_at": {"$gte": cutoff_date}},
        {"_id": 0}
    ).sort("created_at", -1))
    return logs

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
