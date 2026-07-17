"""
services/db_service.py — MongoDB service for chat history and quiz results.

Handles all database interactions. Designed to be fault-tolerant: if
MongoDB is unavailable, operations degrade gracefully to local JSON storage
without crashing the application.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import os
import json

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, OperationFailure, ServerSelectionTimeoutError

logger = logging.getLogger(__name__)


def parse_date(val: Any) -> datetime | Any:
    """Parse date from ISO format string back to datetime object if local JSON database is used."""
    if isinstance(val, str):
        try:
            if val.endswith('Z'):
                val = val[:-1] + '+00:00'
            return datetime.fromisoformat(val)
        except ValueError:
            pass
    return val


class DBService:
    """
    MongoDB service singleton with local JSON persistence fallback.

    Collections / JSON files:
    - chat_sessions   : Chat messages per session per user
    - quiz_results    : Quiz attempt records per user
    """

    _instance: DBService | None = None

    def __new__(cls) -> "DBService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = None
            cls._instance._db = None
            cls._instance._configured = False
            cls._instance._local_db_dir = "./data/local_db"
            os.makedirs(cls._instance._local_db_dir, exist_ok=True)
        return cls._instance

    # ── Configuration ──────────────────────────────────────────────────────────

    def configure(self, mongo_uri: str, db_name: str) -> bool:
        """
        Connect to MongoDB and verify connectivity.

        Args:
            mongo_uri: MongoDB connection URI.
            db_name: Database name to use.

        Returns:
            True if connection succeeded, False otherwise.
        """
        try:
            self._client = MongoClient(
                mongo_uri,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
            )
            # Force connection check
            self._client.admin.command("ping")
            self._db = self._client[db_name]
            self._configured = True
            self._ensure_indexes()
            logger.info("MongoDB connected: db=%s", db_name)
            return True
        except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
            logger.warning("MongoDB unavailable — running with local JSON fallback: %s", exc)
            self._configured = False
            return False
        except Exception as exc:
            logger.error("MongoDB configuration error: %s", exc)
            self._configured = False
            return False

    def _ensure_indexes(self) -> None:
        """Create indexes for efficient querying."""
        if not self._configured or self._db is None:
            return
        try:
            self._db.chat_sessions.create_index("session_id")
            self._db.chat_sessions.create_index("user_id")
            self._db.chat_sessions.create_index("timestamp")
            self._db.quiz_results.create_index("session_id")
            self._db.quiz_results.create_index("user_id")
            self._db.quiz_results.create_index([("session_id", 1), ("topic", 1)])
            logger.debug("MongoDB indexes ensured")
        except OperationFailure as exc:
            logger.warning("Could not create MongoDB indexes: %s", exc)

    def is_configured(self) -> bool:
        """Return True if MongoDB is connected and ready."""
        return self._configured and self._db is not None

    def _col(self, name: str):
        """Internal helper to get a collection."""
        return self._db[name]

    # ── Local File System Fallback Helpers ─────────────────────────────────────

    def _get_local_path(self, name: str) -> str:
        return os.path.join(self._local_db_dir, f"{name}.json")

    def _load_local_data(self, name: str) -> list[dict[str, Any]]:
        path = self._get_local_path(name)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Parse timestamps
                for doc in data:
                    if "timestamp" in doc:
                        doc["timestamp"] = parse_date(doc["timestamp"])
                return data
        except Exception as exc:
            logger.error("Failed to load local data for %s: %s", name, exc)
            return []

    def _save_local_data(self, name: str, data: list[dict[str, Any]]) -> None:
        path = self._get_local_path(name)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
        except Exception as exc:
            logger.error("Failed to save local data for %s: %s", name, exc)

    # ── Chat Session Methods ───────────────────────────────────────────────────

    def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        topic: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Persist a single chat message.
        """
        doc = {
            "session_id": session_id,
            "user_id": user_id,
            "role": role,
            "content": content,
            "topic": topic,
            "timestamp": datetime.now(timezone.utc),
            "metadata": metadata or {},
        }

        if self.is_configured():
            try:
                self._col("chat_sessions").insert_one(doc)
                return True
            except Exception as exc:
                logger.error("save_message MongoDB failed, falling back to local: %s", exc)

        # Fallback to local JSON
        try:
            messages = self._load_local_data("chat_sessions")
            messages.append(doc)
            self._save_local_data("chat_sessions", messages)
            return True
        except Exception as exc:
            logger.error("save_message local fallback failed: %s", exc)
            return False

    def get_session_messages(
        self,
        session_id: str,
        limit: int = 50,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve the most recent messages for a session.
        """
        if self.is_configured():
            try:
                query = {"session_id": session_id}
                if user_id:
                    query["user_id"] = user_id
                cursor = (
                    self._col("chat_sessions")
                    .find(query, {"_id": 0})
                    .sort("timestamp", 1)
                    .limit(limit)
                )
                return list(cursor)
            except Exception as exc:
                logger.error("get_session_messages MongoDB failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            messages = self._load_local_data("chat_sessions")
            filtered = [
                m for m in messages
                if m.get("session_id") == session_id and (not user_id or m.get("user_id") == user_id)
            ]
            filtered.sort(key=lambda x: x.get("timestamp") or datetime.min)
            return filtered[-limit:]
        except Exception as exc:
            logger.error("get_session_messages local fallback failed: %s", exc)
            return []

    def list_sessions(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List all unique chat sessions for a user with their message counts.
        """
        if self.is_configured():
            try:
                query = {}
                if user_id:
                    query["user_id"] = user_id

                pipeline = [
                    {"$match": query},
                    {
                        "$group": {
                            "_id": "$session_id",
                            "message_count": {"$sum": 1},
                            "last_active": {"$max": "$timestamp"},
                            "topics": {"$addToSet": "$topic"},
                        }
                    },
                    {"$sort": {"last_active": -1}},
                    {"$limit": 100},
                ]
                results = list(self._col("chat_sessions").aggregate(pipeline))
                return [
                    {
                        "session_id": r["_id"],
                        "message_count": r["message_count"],
                        "last_active": r["last_active"].isoformat() if r.get("last_active") else None,
                        "topics": [t for t in r.get("topics", []) if t],
                    }
                    for r in results
                ]
            except Exception as exc:
                logger.error("list_sessions MongoDB failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            messages = self._load_local_data("chat_sessions")
            groups: dict[str, dict[str, Any]] = {}
            for m in messages:
                if user_id and m.get("user_id") != user_id:
                    continue
                sid = m.get("session_id")
                if not sid:
                    continue
                ts = m.get("timestamp") or datetime.min
                topic = m.get("topic")
                
                if sid not in groups:
                    groups[sid] = {
                        "session_id": sid,
                        "message_count": 0,
                        "last_active": ts,
                        "topics": set(),
                    }
                groups[sid]["message_count"] += 1
                if ts > groups[sid]["last_active"]:
                    groups[sid]["last_active"] = ts
                if topic:
                    groups[sid]["topics"].add(topic)
            
            sessions_list = list(groups.values())
            sessions_list.sort(key=lambda x: x["last_active"], reverse=True)
            for s in sessions_list:
                s["last_active"] = s["last_active"].isoformat() if s["last_active"] != datetime.min else None
                s["topics"] = list(s["topics"])
            return sessions_list[:100]
        except Exception as exc:
            logger.error("list_sessions local fallback failed: %s", exc)
            return []

    def delete_session(self, session_id: str, user_id: Optional[str] = None) -> int:
        """
        Delete all messages for a session.
        """
        if self.is_configured():
            try:
                query = {"session_id": session_id}
                if user_id:
                    query["user_id"] = user_id
                result = self._col("chat_sessions").delete_many(query)
                return result.deleted_count
            except Exception as exc:
                logger.error("delete_session MongoDB failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            messages = self._load_local_data("chat_sessions")
            initial_count = len(messages)
            messages = [
                m for m in messages
                if not (m.get("session_id") == session_id and (not user_id or m.get("user_id") == user_id))
            ]
            deleted = initial_count - len(messages)
            if deleted > 0:
                self._save_local_data("chat_sessions", messages)
            return deleted
        except Exception as exc:
            logger.error("delete_session local fallback failed: %s", exc)
            return 0

    # ── Quiz Result Methods ────────────────────────────────────────────────────

    def save_quiz_result(
        self,
        session_id: str,
        topic: str,
        score: float,
        total_questions: int,
        answers: List[Dict[str, Any]],
        difficulty: str = "beginner",
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Save a completed quiz attempt.
        """
        doc = {
            "session_id": session_id,
            "user_id": user_id,
            "topic": topic,
            "difficulty": difficulty,
            "score": score,
            "total_questions": total_questions,
            "correct_count": round(score * total_questions / 100),
            "answers": answers,
            "timestamp": datetime.now(timezone.utc),
        }

        if self.is_configured():
            try:
                self._col("quiz_results").insert_one(doc)
                return True
            except Exception as exc:
                logger.error("save_quiz_result MongoDB failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            quizzes = self._load_local_data("quiz_results")
            quizzes.append(doc)
            self._save_local_data("quiz_results", quizzes)
            return True
        except Exception as exc:
            logger.error("save_quiz_result local fallback failed: %s", exc)
            return False

    def get_quiz_history(
        self,
        session_id: str,
        limit: int = 20,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve past quiz results for a session.
        """
        if self.is_configured():
            try:
                query = {"session_id": session_id}
                if user_id:
                    query["user_id"] = user_id
                cursor = (
                    self._col("quiz_results")
                    .find(query, {"_id": 0})
                    .sort("timestamp", -1)
                    .limit(limit)
                )
                results = []
                for doc in cursor:
                    if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
                        doc["timestamp"] = doc["timestamp"].isoformat()
                    results.append(doc)
                return results
            except Exception as exc:
                logger.error("get_quiz_history MongoDB failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            quizzes = self._load_local_data("quiz_results")
            filtered = [
                q for q in quizzes
                if q.get("session_id") == session_id and (not user_id or q.get("user_id") == user_id)
            ]
            filtered.sort(key=lambda x: x.get("timestamp") or datetime.min, reverse=True)
            results = []
            for doc in filtered[:limit]:
                # Clone doc to avoid mutating original file data cache
                doc_copy = doc.copy()
                if "timestamp" in doc_copy and hasattr(doc_copy["timestamp"], "isoformat"):
                    doc_copy["timestamp"] = doc_copy["timestamp"].isoformat()
                results.append(doc_copy)
            return results
        except Exception as exc:
            logger.error("get_quiz_history local fallback failed: %s", exc)
            return []

    # ── Learning Progress Methods ──────────────────────────────────────────────

    def get_progress(self, session_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get the learning progress record for a session.
        """
        chat_stats = {}
        quiz_stats = {}

        if self.is_configured():
            try:
                # Chat Aggregate
                match_q = {"session_id": session_id}
                if user_id:
                    match_q["user_id"] = user_id
                    
                pipeline = [
                    {"$match": match_q},
                    {
                        "$group": {
                            "_id": "$topic",
                            "message_count": {"$sum": 1},
                            "last_active": {"$max": "$timestamp"},
                        }
                    },
                ]
                chat_stats = {
                    r["_id"]: {
                        "message_count": r["message_count"],
                        "last_active": r["last_active"].isoformat() if r.get("last_active") else None,
                    }
                    for r in self._col("chat_sessions").aggregate(pipeline)
                    if r["_id"]
                }

                # Quiz Aggregate
                quiz_pipeline = [
                    {"$match": match_q},
                    {
                        "$group": {
                            "_id": "$topic",
                            "avg_score": {"$avg": "$score"},
                            "attempts": {"$sum": 1},
                            "best_score": {"$max": "$score"},
                        }
                    },
                ]
                quiz_stats = {
                    r["_id"]: {
                        "avg_score": round(r["avg_score"], 1),
                        "attempts": r["attempts"],
                        "best_score": round(r["best_score"], 1),
                    }
                    for r in self._col("quiz_results").aggregate(quiz_pipeline)
                }

                return {
                    "session_id": session_id,
                    "topics_studied": list(chat_stats.keys()),
                    "chat_stats": chat_stats,
                    "quiz_stats": quiz_stats,
                }
            except Exception as exc:
                logger.error("get_progress MongoDB aggregate failed, falling back: %s", exc)

        # Fallback to local JSON
        try:
            messages = self._load_local_data("chat_sessions")
            chat_groups: dict[str, dict[str, Any]] = {}
            for m in messages:
                if m.get("session_id") != session_id or (user_id and m.get("user_id") != user_id):
                    continue
                topic = m.get("topic")
                if not topic:
                    continue
                ts = m.get("timestamp") or datetime.min
                if topic not in chat_groups:
                    chat_groups[topic] = {"message_count": 0, "last_active": ts}
                chat_groups[topic]["message_count"] += 1
                if ts > chat_groups[topic]["last_active"]:
                    chat_groups[topic]["last_active"] = ts

            for t_data in chat_groups.values():
                t_data["last_active"] = t_data["last_active"].isoformat() if t_data["last_active"] != datetime.min else None

            quizzes = self._load_local_data("quiz_results")
            quiz_groups: dict[str, list[float]] = {}
            for q in quizzes:
                if q.get("session_id") != session_id or (user_id and q.get("user_id") != user_id):
                    continue
                topic = q.get("topic")
                if not topic:
                    continue
                score = q.get("score", 0.0)
                if topic not in quiz_groups:
                    quiz_groups[topic] = []
                quiz_groups[topic].append(score)

            quiz_stats = {}
            for topic, scores in quiz_groups.items():
                quiz_stats[topic] = {
                    "avg_score": round(sum(scores) / len(scores), 1),
                    "attempts": len(scores),
                    "best_score": round(max(scores), 1),
                }

            return {
                "session_id": session_id,
                "topics_studied": list(chat_groups.keys()),
                "chat_stats": chat_groups,
                "quiz_stats": quiz_stats,
            }
        except Exception as exc:
            logger.error("get_progress local fallback failed: %s", exc)
            return self._empty_progress(session_id)

    @staticmethod
    def _empty_progress(session_id: str) -> Dict[str, Any]:
        return {
            "session_id": session_id,
            "topics_studied": [],
            "chat_stats": {},
            "quiz_stats": {},
        }


_db_service: DBService | None = None


def get_db_service() -> DBService:
    """Return the global DBService singleton."""
    global _db_service
    if _db_service is None:
        _db_service = DBService()
    return _db_service
