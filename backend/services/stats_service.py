"""
services/stats_service.py — Tracks token usage, script generation, and general metrics.
"""

import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any

logger = logging.getLogger(__name__)

STATS_FILE = "./data/local_db/usage_stats.json"

class StatsService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            import threading
            cls._instance._lock = threading.Lock()
            cls._instance._init_stats()
        return cls._instance

    def _init_stats(self):
        os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)
        if not os.path.exists(STATS_FILE):
            # Prepopulate with 7 days of empty history
            today = datetime.now(timezone.utc).date()
            daily_history = []
            
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                daily_history.append({
                    "date": day.isoformat(),
                    "tokens": 0,
                    "scripts": 0,
                    "chats": 0,
                    "jenkins": 0
                })

            initial_data = {
                "total_tokens": 0,
                "scripts_generated": 0,
                "chat_messages": 0,
                "jenkins_runs": 0,
                "model_distribution": {},
                "daily_usage": daily_history,
                "user_usage": {}
            }
            self._save(initial_data)

    def _load(self) -> Dict[str, Any]:
        with self._lock:
            try:
                if os.path.exists(STATS_FILE):
                    with open(STATS_FILE, "r", encoding="utf-8") as f:
                        return json.load(f)
            except Exception as exc:
                logger.error("Failed to load stats: %s", exc)
            return {}

    def _save(self, data: Dict[str, Any]):
        with self._lock:
            try:
                with open(STATS_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception as exc:
                logger.error("Failed to save stats: %s", exc)

    def get_stats(self) -> Dict[str, Any]:
        stats = self._load()
        from services.auth_service import get_auth_service
        try:
            # Query the actual users from database
            db_users = get_auth_service().list_users()
            stats["users_count"] = len(db_users)
            
            user_usage = stats.setdefault("user_usage", {})
            updated_user_usage = {}
            colors = ["#3B82F6", "#10B981", "#EC4899", "#F59E0B", "#EF4444", "#6366F1", "#8B5CF6"]
            
            for i, u in enumerate(db_users):
                username = u["username"]
                existing_data = user_usage.get(username, {})
                updated_user_usage[username] = {
                    "name": username.replace(".", " ").upper(),
                    "username": username,
                    "tokens": existing_data.get("tokens", 0),
                    "scripts": existing_data.get("scripts", 0),
                    "chats": existing_data.get("chats", 0),
                    "jenkins": existing_data.get("jenkins", 0),
                    "passed": existing_data.get("passed", 0),
                    "reviewed": existing_data.get("reviewed", 0),
                    "color": existing_data.get("color", colors[i % len(colors)])
                }
            stats["user_usage"] = updated_user_usage
        except Exception as exc:
            logger.error("Failed to dynamically load users in get_stats: %s", exc)
            stats["users_count"] = 1
        return stats

    def record_usage(self, tokens: int, username: str = None, is_script: bool = False, is_chat: bool = False, is_jenkins: bool = False, is_passed: bool = False, is_reviewed: bool = False, model: str = None):
        stats = self._load()
        if not stats:
            return

        # Increment totals
        stats["total_tokens"] = stats.get("total_tokens", 0) + tokens
        if is_script:
            stats["scripts_generated"] = stats.get("scripts_generated", 0) + 1
        if is_chat:
            stats["chat_messages"] = stats.get("chat_messages", 0) + 1
        if is_jenkins:
            stats["jenkins_runs"] = stats.get("jenkins_runs", 0) + 1
        if is_reviewed:
            stats["scripts_reviewed"] = stats.get("scripts_reviewed", 0) + 1

        # Track models
        if model:
            dist = stats.setdefault("model_distribution", {})
            dist[model] = dist.get(model, 0) + 1

        # Track user usage
        if username:
            user_usage = stats.setdefault("user_usage", {})
            user_data = user_usage.setdefault(username, {
                "name": username.replace(".", " ").upper(),
                "username": username,
                "tokens": 0,
                "scripts": 0,
                "chats": 0,
                "jenkins": 0,
                "passed": 0,
                "reviewed": 0,
                "color": "#3B82F6"
            })
            user_data["tokens"] += tokens
            if is_script:
                user_data["scripts"] += 1
            if is_chat:
                user_data["chats"] += 1
            if is_jenkins:
                user_data["jenkins"] += 1
            if is_passed:
                user_data["passed"] += 1
            if is_reviewed:
                user_data["reviewed"] = user_data.get("reviewed", 0) + 1

        # Update daily usage
        today_str = datetime.now(timezone.utc).date().isoformat()
        daily = stats.setdefault("daily_usage", [])
        
        # Find if today already exists
        today_entry = next((entry for entry in daily if entry["date"] == today_str), None)
        if not today_entry:
            today_entry = {
                "date": today_str,
                "tokens": 0,
                "scripts": 0,
                "chats": 0,
                "jenkins": 0
            }
            daily.append(today_entry)
            # Keep only last 14 days
            if len(daily) > 14:
                daily.pop(0)
        
        today_entry["tokens"] += tokens
        if is_script:
            today_entry["scripts"] += 1
        if is_chat:
            today_entry["chats"] += 1
        if is_jenkins:
            today_entry["jenkins"] += 1

        self._save(stats)

def get_stats_service() -> StatsService:
    return StatsService()
