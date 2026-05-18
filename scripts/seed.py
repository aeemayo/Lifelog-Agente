import sys
import os
import random
from datetime import datetime, timedelta

# Ensure we can import app modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db import get_db
from app.config import DEFAULT_USER_ID

USER_ID = DEFAULT_USER_ID

def seed_data():
    if os.getenv("SEED_CONFIRM") != "lifelog-dev-seed":
        print("Refusing to seed without SEED_CONFIRM=lifelog-dev-seed")
        return

    try:
        db = get_db()
    except Exception as e:
        print(f"Error connecting to database: {e}")
        return

    # Clear existing data for this user
    db.goals.delete_many({"user_id": USER_ID})
    db.logs.delete_many({"user_id": USER_ID})
    db.insights.delete_many({"user_id": USER_ID})

    # 1. Seed Goals
    goals = [
        {"user_id": USER_ID, "metric": "sleep_hours", "target": 8, "period": "daily", "created_at": datetime.utcnow()},
        {"user_id": USER_ID, "metric": "energy", "target": 7, "period": "daily", "created_at": datetime.utcnow()},
        {"user_id": USER_ID, "metric": "exercise", "target": True, "period": "daily", "created_at": datetime.utcnow()},
        {"user_id": USER_ID, "metric": "water_litres", "target": 2.5, "period": "daily", "created_at": datetime.utcnow()}
    ]
    db.goals.insert_many(goals)

    # 2. Seed Logs (Past 21 days)
    moods = ["focused", "anxious", "tired", "happy", "neutral", "stressed"]
    note_options = [
        "Productive day at work, felt good.",
        "A bit stressed with deadlines.",
        "Relaxing evening, caught up on reading.",
        "Hard workout, exhausted but happy.",
        "Struggled to stay focused today.",
        "Great day, spent time with friends."
    ]
    tags_options = ["work", "rest", "gym", "social", "reading", "coding", "stress"]
    
    logs = []
    base_date = datetime.utcnow()

    for i in range(21):
        log_date = base_date - timedelta(days=i)
        
        # Randomize values
        sleep = round(random.uniform(5.0, 8.5), 1)
        mood = random.choice(moods)
        energy = random.randint(4, 9)
        
        exercise = random.random() < 0.6  # 60% chance
        exercise_type = random.choice(["gym", "run", "walk"]) if exercise else None
        
        water = round(random.uniform(1.0, 3.0), 1)
        notes = note_options[i % len(note_options)]
        
        tags = random.sample(tags_options, 2)

        log = {
            "user_id": USER_ID,
            "created_at": log_date,
            "sleep_hours": sleep,
            "mood": mood,
            "energy": energy,
            "exercise": exercise,
            "exercise_type": exercise_type,
            "water_litres": water,
            "notes": notes,
            "tags": tags
        }
        logs.append(log)

    db.logs.insert_many(logs)
    
    print(f"Seeded {len(logs)} logs and {len(goals)} goals for user {USER_ID}")

if __name__ == "__main__":
    seed_data()
