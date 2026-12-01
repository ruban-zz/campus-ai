"""Data layer for Campus AI.

MongoDB Atlas is the primary store.  When the cluster is unreachable the app
falls back to a JSON document store (``local_store.py``) so the demo remains
usable offline.  All public helpers are Streamlit-cached where reads are
expensive, and every write invalidates the relevant cache.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time
import uuid
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path

import bcrypt
import pytz
import streamlit as st
from pymongo import MongoClient
from user_agents import parse

# --------------------------------------------------------------------- storage
MONGO_TIMEOUT_MS = 2500


def _secret(key: str, default: str = "") -> str:
    try:
        value = st.secrets.get(key, default)
        return str(value).strip() if value is not None else default
    except Exception:
        return default


_env_mongo = os.getenv("MONGO_URI")
MONGO_URI = _env_mongo if _env_mongo is not None else _secret("MONGO_URI")
try:
    client = (
        MongoClient(
            MONGO_URI,
            serverSelectionTimeoutMS=MONGO_TIMEOUT_MS,
            connectTimeoutMS=MONGO_TIMEOUT_MS,
            socketTimeoutMS=8000,
        )
        if MONGO_URI
        else None
    )
except Exception as exc:  # malformed URI should not crash the app
    print(f"MongoDB client could not be created: {exc}")
    client = None


def _connect():
    if client is None:
        return None
    try:
        client.admin.command("ping")
        return client["university_chatbot"]
    except Exception as exc:
        print(f"MongoDB Atlas unreachable, using local store: {exc}")
        return None


db = _connect()
STORAGE = "mongodb" if db is not None else "local"
if db is None:
    from local_store import LocalDatabase

    override = os.getenv("LOCAL_DB_PATH") or _secret("LOCAL_DB_PATH")
    if override:
        STORAGE_PATH = Path(override).expanduser()
    else:
        STORAGE_PATH = Path(os.getenv("LOCALAPPDATA", ".")) / "CampusAI" / "local_db.json"
    db = LocalDatabase(STORAGE_PATH)
else:
    STORAGE_PATH = "MongoDB Atlas · university_chatbot"

# Collections
chat_collection = db["chat_history"]
course_data_collection = db["course_data"]
admin_collection = db["admins"]
user_collection = db["users"]
audit_collection = db["audit_log"]
feedback_collection = db["feedback"]
faq_collection = db["faqs"]
model_config_collection = db["model_config"]

_INITIALIZED = False
_INIT_LOCK = threading.Lock()


def _clear(func) -> None:
    """Clear one Streamlit cache without clearing the whole app."""
    try:
        func.clear()
    except Exception:
        pass


def _ensure_indexes() -> None:
    """Create the indexes used by the dashboards. Local store is a no-op."""
    try:
        admin_collection.create_index("username", unique=True)
        chat_collection.create_index([("user_id", 1), ("timestamp", -1)])
        chat_collection.create_index([("timestamp", -1)])
        user_collection.create_index("user_id", unique=True)
        user_collection.create_index([("last_active", -1)])
        audit_collection.create_index([("timestamp", -1)])
        faq_collection.create_index([("usage_count", -1)])
    except Exception as exc:
        print(f"Index creation skipped: {exc}")


def init_database() -> None:
    """Seed the default admin and course catalogue once per process."""
    global _INITIALIZED
    if _INITIALIZED:
        return
    with _INIT_LOCK:
        if _INITIALIZED:
            return

        if admin_collection.find_one({"username": "campus_admin"}) is None:
            admin_collection.insert_one(
                {
                    "username": "campus_admin",
                    "password": bcrypt.hashpw(
                        "campus_admin_init".encode("utf-8"), bcrypt.gensalt()
                    ),
                    "password_changed_at": None,
                    "created_at": datetime.now(),
                }
            )

        if course_data_collection.count_documents({}) == 0:
            course_data_collection.insert_one(
                {
                    "courses": {
                        "B.Tech": {
                            "duration": "4 years",
                            "fees": "60,000 INR per semester",
                            "semesters": 8,
                            "subjects": {
                                "Sem 1": [
                                    "Mathematics 1",
                                    "Physics",
                                    "Chemistry",
                                    "Engineering Mechanics",
                                    "Computer Programming",
                                ]
                            },
                        },
                        "B.Sc": {
                            "duration": "3 years",
                            "fees": "40,000 INR per semester",
                            "semesters": 6,
                            "subjects": {
                                "Sem 1": [
                                    "Biology",
                                    "Chemistry",
                                    "Physics",
                                    "Mathematics",
                                    "Computer Applications",
                                ]
                            },
                        },
                        "BCA": {
                            "duration": "3 years",
                            "fees": "50,000 INR per semester",
                            "semesters": 6,
                            "subjects": {
                                "Sem 1": [
                                    "C Programming",
                                    "Digital Electronics",
                                    "Mathematics",
                                    "Statistics",
                                    "English",
                                ]
                            },
                        },
                    }
                }
            )

        _ensure_indexes()
        _INITIALIZED = True


# --------------------------------------------------------------------- helpers
def _request_header(name: str, default: str = "") -> str:
    """Read a request header via st.context (st.request_header does not exist)."""
    try:
        headers = st.context.headers
        return headers.get(name, default) or default
    except Exception:
        return default


def _client_ip() -> str:
    forwarded = _request_header("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return "local"


def get_browser_fingerprint() -> str:
    """Generate a simple browser fingerprint (kept for audit/demo use)."""
    user_agent = _request_header("User-Agent")
    user_agent_info = parse(user_agent)
    fingerprint = {
        "browser": user_agent_info.browser.family,
        "os": user_agent_info.os.family,
        "device": user_agent_info.device.family,
        "ip": _client_ip(),
    }
    return json.dumps(fingerprint)


# --------------------------------------------------------------------- auth
_DUMMY_HASH: bytes | None = None
_DUMMY_LOCK = threading.Lock()
_LOGIN_FAILURES: dict[str, list[float]] = {}
_LOGIN_LOCK = threading.Lock()
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 600
LOGIN_LOCKOUT_SECONDS = 300
SESSION_HOURS = 12


def _dummy_hash() -> bytes:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        with _DUMMY_LOCK:
            if _DUMMY_HASH is None:
                _DUMMY_HASH = bcrypt.hashpw(
                    b"campus-invalid-password", bcrypt.gensalt()
                )
    return _DUMMY_HASH


def _check_password(password: str, hashed: bytes | None) -> bool:
    if not password or not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed)
    except (TypeError, ValueError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _login_key(username: str) -> str:
    return f"{(username or '').strip().lower()}|{_client_ip()}"


def _prune_attempts(key: str, now: float) -> list[float]:
    attempts = [t for t in _LOGIN_FAILURES.get(key, []) if now - t < LOGIN_WINDOW_SECONDS]
    if attempts:
        _LOGIN_FAILURES[key] = attempts
    else:
        _LOGIN_FAILURES.pop(key, None)
    return attempts


def login_lock_remaining(username: str) -> int:
    """Seconds remaining in the current lockout, or 0 when login is allowed."""
    key = _login_key(username)
    now = time.time()
    with _LOGIN_LOCK:
        attempts = _prune_attempts(key, now)
        if len(attempts) >= LOGIN_MAX_FAILURES:
            remaining = int(LOGIN_LOCKOUT_SECONDS - (now - attempts[-1]))
            return max(remaining, 0)
    return 0


def record_login_failure(username: str) -> None:
    key = _login_key(username)
    now = time.time()
    with _LOGIN_LOCK:
        attempts = _prune_attempts(key, now)
        attempts.append(now)
        _LOGIN_FAILURES[key] = attempts[-LOGIN_MAX_FAILURES * 2 :]


def clear_login_failures(username: str) -> None:
    with _LOGIN_LOCK:
        _LOGIN_FAILURES.pop(_login_key(username), None)


def verify_admin(username: str, password: str) -> str | None:
    """Verify credentials and return a one-time session token.

    The token itself is never stored. Only its SHA-256 hash is persisted, so a
    database dump cannot be replayed as a live admin session.
    """
    username = (username or "").strip()
    if not username or not password:
        return None
    if login_lock_remaining(username):
        return None

    admin = admin_collection.find_one({"username": username})
    stored = admin.get("password") if admin else _dummy_hash()
    password_ok = _check_password(password, stored)
    if not admin or not password_ok:
        record_login_failure(username)
        return None

    clear_login_failures(username)
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    admin_collection.update_one(
        {"username": username},
        {
            "$set": {
                "session_token_hash": _token_hash(token),
                "session_expires_at": now + timedelta(hours=SESSION_HOURS),
                "last_login": now,
                "last_ip": _client_ip(),
            },
            # Drop the plaintext token written by older versions.
            "$unset": {"session_token": ""},
        },
    )
    return token


def verify_admin_session(session_token: str | None) -> bool:
    """Check a session token without writing on every Streamlit rerun."""
    if not session_token:
        return False
    now = datetime.now()
    try:
        admin = admin_collection.find_one(
            {
                "session_token_hash": _token_hash(session_token),
                "session_expires_at": {"$gte": now},
            }
        )
        if not admin:
            return False
        expires = admin.get("session_expires_at")
        if isinstance(expires, str):
            try:
                expires = datetime.fromisoformat(expires)
            except ValueError:
                expires = None
        # Sliding expiry: extend only when the session is near its end. This
        # avoids a database write on every widget interaction.
        if expires and expires < now + timedelta(hours=2):
            admin_collection.update_one(
                {"_id": admin["_id"]},
                {"$set": {"session_expires_at": now + timedelta(hours=SESSION_HOURS)}},
            )
        return True
    except Exception:
        return False


def invalidate_admin_session(session_token: str | None) -> None:
    """Clear a session hash so a logged-out token cannot be replayed."""
    if not session_token:
        return
    try:
        admin_collection.update_one(
            {"session_token_hash": _token_hash(session_token)},
            {"$set": {"session_token_hash": None, "session_expires_at": None}},
        )
        _clear(get_admin_profile)
    except Exception as exc:
        print(f"Error invalidating admin session: {exc}")


def change_admin_password(username: str, current_password: str, new_password: str) -> bool:
    """Change an admin password and invalidate existing sessions."""
    username = (username or "").strip()
    if not username or not current_password or not new_password:
        return False
    if len(new_password) < 8 or len(new_password.encode("utf-8")) > 72:
        return False
    try:
        admin = admin_collection.find_one({"username": username})
        if not admin or not _check_password(current_password, admin.get("password")):
            return False
        if _check_password(new_password, admin.get("password")):
            return False
        new_hash = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt())
        admin_collection.update_one(
            {"username": username},
            {
                "$set": {
                    "password": new_hash,
                    "password_changed_at": datetime.now(),
                    "session_token_hash": None,
                    "session_expires_at": None,
                }
            },
        )
        _clear(get_admin_profile)
        return True
    except Exception as exc:
        print(f"Error changing admin password: {exc}")
        return False


@st.cache_data(ttl=60, show_spinner=False)
def get_admin_profile(username: str) -> dict:
    """Non-sensitive admin fields used by the dashboard."""
    try:
        doc = admin_collection.find_one(
            {"username": username},
            {"password": 0, "session_token_hash": 0, "session_expires_at": 0},
        )
        if not doc:
            return {}
        doc.pop("_id", None)
        return doc
    except Exception:
        return {}


def admin_needs_password_change(username: str) -> bool:
    return not bool(get_admin_profile(username).get("password_changed_at"))


# --------------------------------------------------------------------- users
_SESSION_PING_SECONDS = 300


def get_or_create_user_session() -> str:
    """Get or create a user session.

    ``last_active`` is refreshed at most once every five minutes. The old code
    wrote to the database on every Streamlit rerun, which was the largest
    source of local-store latency.
    """
    now = datetime.now()
    if "user_id" not in st.session_state:
        user_id = str(uuid.uuid4())
        st.session_state.user_id = user_id
        st.session_state["_user_last_ping"] = now
        user_collection.insert_one(
            {
                "user_id": user_id,
                "created_at": now,
                "last_active": now,
                "access_count": 1,
            }
        )
        _clear(get_user_stats)
        _clear(get_users_sessions)
        return user_id

    user_id = st.session_state.user_id
    last_ping = st.session_state.get("_user_last_ping")
    if not last_ping or (now - last_ping).total_seconds() >= _SESSION_PING_SECONDS:
        user_collection.update_one(
            {"user_id": user_id}, {"$set": {"last_active": now}}
        )
        st.session_state["_user_last_ping"] = now
        _clear(get_user_stats)
        _clear(get_users_sessions)
    return user_id


# --------------------------------------------------------------------- chat
@st.cache_data(ttl=15, show_spinner=False)
def get_chat_history(
    user_id: str | None = None,
    limit: int = 200,
    projection: dict | None = None,
) -> list[dict]:
    """Recent chat rows, newest first. Always use a limit on dashboards."""
    query = {}
    if user_id:
        query["user_id"] = user_id
    try:
        cursor = chat_collection.find(query, projection).sort("timestamp", -1)
        if limit:
            cursor = cursor.limit(int(limit))
        return list(cursor)
    except Exception as exc:
        print(f"Error fetching chat history: {exc}")
        return []


def save_chat(user_message: str, bot_response: str, user_id: str | None = None) -> bool:
    """Persist one exchange. The caller passes its existing user id."""
    try:
        user_id = user_id or get_or_create_user_session()
        message = user_message or ""
        courses = get_course_data()
        course_inquiry = next(
            (name for name in courses if name.lower() in message.lower()), None
        )
        chat_collection.insert_one(
            {
                "timestamp": datetime.now(pytz.timezone("Asia/Kolkata")),
                "user_id": user_id,
                "user_message": message,
                "bot_response": bot_response or "",
                "course_inquiry": course_inquiry,
            }
        )
        _clear(get_chat_history)
        _clear(get_chat_summary)
        _clear(get_user_stats)
        _clear(get_course_inquiry_stats)
        return True
    except Exception as exc:
        print(f"Error saving chat: {exc}")
        return False


def _date_bound(value, end: bool = False):
    """Turn a date picker value into an IST-aware datetime bound.

    Chat timestamps are written with the IST offset, so bounds must carry the
    same timezone.  Naive bounds made MongoDB shift the window by 5h30m and
    made the local store reject every row.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return pytz.timezone("Asia/Kolkata").localize(value)
        return value
    if isinstance(value, date):
        start = pytz.timezone("Asia/Kolkata").localize(
            datetime.combine(value, dtime.min)
        )
        return start + timedelta(days=1) if end else start
    return value


@st.cache_data(ttl=30, show_spinner=False)
def get_chat_summary(start_date=None, end_date=None) -> dict:
    """Cheap aggregates for the overview cards and top-questions list."""
    match: dict = {}
    bounds: dict = {}
    start = _date_bound(start_date)
    end = _date_bound(end_date, end=True)
    if start:
        bounds["$gte"] = start
    if end:
        if isinstance(end_date, datetime):
            bounds["$lte"] = end
        else:
            bounds["$lt"] = end
    if bounds:
        match["timestamp"] = bounds

    try:
        messages = chat_collection.count_documents(match)
        unique_users = len(chat_collection.distinct("user_id", match))
        active_days = len(
            list(
                chat_collection.aggregate(
                    [
                        {"$match": match},
                        {
                            "$group": {
                                "_id": {
                                    "$dateToString": {
                                        "format": "%Y-%m-%d",
                                        "date": "$timestamp",
                                    }
                                }
                            }
                        },
                    ]
                )
            )
        )
        top = list(
            chat_collection.aggregate(
                [
                    {"$match": match},
                    {"$group": {"_id": "$user_message", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                    {"$limit": 5},
                ]
            )
        )
        return {
            "messages": messages,
            "unique_users": unique_users,
            "active_days": active_days,
            "top_questions": [
                {"question": row.get("_id") or "", "count": row.get("count", 0)}
                for row in top
            ],
        }
    except Exception as exc:
        print(f"Error summarising chats: {exc}")
        return {"messages": 0, "unique_users": 0, "active_days": 0, "top_questions": []}


def delete_chat(chat_id) -> bool:
    """Delete a chat by ``_id`` (or by position for legacy callers)."""
    try:
        if isinstance(chat_id, int):
            chats = list(chat_collection.find().sort("timestamp", -1))
            if 0 <= chat_id < len(chats):
                chat_id = chats[chat_id]["_id"]
            else:
                return False
        result = chat_collection.delete_one({"_id": chat_id})
        deleted = getattr(result, "deleted_count", 0) > 0
        if deleted:
            _clear(get_chat_history)
            _clear(get_chat_summary)
            _clear(get_course_inquiry_stats)
        return deleted
    except Exception as exc:
        print(f"Error deleting chat: {exc}")
        return False


# --------------------------------------------------------------------- courses
@st.cache_data(ttl=60, show_spinner=False)
def get_course_data() -> dict:
    try:
        data = course_data_collection.find_one()
        return data.get("courses", {}) if data else {}
    except Exception as exc:
        print(f"Error fetching course data: {exc}")
        return {}


def update_course_data(courses: dict) -> bool:
    try:
        course_data_collection.update_one(
            {}, {"$set": {"courses": courses}}, upsert=True
        )
        _clear(get_course_data)
        _clear(get_course_inquiry_stats)
        return True
    except Exception as exc:
        print(f"Error updating course data: {exc}")
        return False


# --------------------------------------------------------------------- analytics
def _empty_user_stats() -> dict:
    now = datetime.now()
    today = datetime.combine(now.date(), dtime.min)
    return {
        "total_users": 0,
        "active_today": 0,
        "new_users_today": 0,
        "active_this_week": 0,
        "active_this_month": 0,
        "returning_users": 0,
        "daily_active_users": [
            {
                "date": (today - timedelta(days=i)).strftime("%Y-%m-%d"),
                "count": 0,
            }
            for i in range(6, -1, -1)
        ],
    }


@st.cache_data(ttl=30, show_spinner=False)
def get_user_stats() -> dict:
    """User activity aggregates. Returns zeroed data instead of raising."""
    try:
        now = datetime.now()
        today_start = datetime.combine(now.date(), dtime.min)
        week_start = today_start - timedelta(days=7)
        month_start = today_start - timedelta(days=30)

        total_users = user_collection.count_documents({})
        active_today = user_collection.count_documents(
            {"last_active": {"$gte": today_start}}
        )
        new_users_today = user_collection.count_documents(
            {"created_at": {"$gte": today_start}}
        )
        active_this_week = user_collection.count_documents(
            {"last_active": {"$gte": week_start}}
        )
        active_this_month = user_collection.count_documents(
            {"last_active": {"$gte": month_start}}
        )
        returning_users = user_collection.count_documents(
            {"access_count": {"$gt": 1}}
        )

        pipeline = [
            {"$match": {"last_active": {"$gte": week_start}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": "%Y-%m-%d",
                            "date": "$last_active",
                        }
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        daily_active = list(user_collection.aggregate(pipeline))
        daily_active_users = []
        for i in range(6, -1, -1):
            day = (today_start - timedelta(days=i)).strftime("%Y-%m-%d")
            count = next(
                (item["count"] for item in daily_active if item["_id"] == day), 0
            )
            daily_active_users.append({"date": day, "count": count})

        return {
            "total_users": total_users,
            "active_today": active_today,
            "new_users_today": new_users_today,
            "active_this_week": active_this_week,
            "active_this_month": active_this_month,
            "returning_users": returning_users,
            "daily_active_users": daily_active_users,
        }
    except Exception as exc:
        print(f"Error fetching user stats: {exc}")
        return _empty_user_stats()


@st.cache_data(ttl=30, show_spinner=False)
def get_course_inquiry_stats() -> dict:
    try:
        pipeline = [
            {"$match": {"course_inquiry": {"$ne": None}}},
            {"$group": {"_id": "$course_inquiry", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        stats = list(chat_collection.aggregate(pipeline))
        return {
            "labels": [row["_id"] for row in stats],
            "values": [row["count"] for row in stats],
            "total_inquiries": sum(row["count"] for row in stats),
        }
    except Exception as exc:
        print(f"Error fetching course inquiries: {exc}")
        return {"labels": [], "values": [], "total_inquiries": 0}


@st.cache_data(ttl=30, show_spinner=False)
def get_users_sessions(limit: int = 200) -> list[dict]:
    try:
        cursor = user_collection.find(
            {},
            {
                "user_id": 1,
                "created_at": 1,
                "last_active": 1,
                "access_count": 1,
                "_id": 0,
            },
        ).sort("last_active", -1)
        if limit:
            cursor = cursor.limit(int(limit))
        return list(cursor)
    except Exception as exc:
        print(f"Error fetching user sessions: {exc}")
        return []


def delete_old_users(days: int) -> int:
    """Delete user session rows whose last activity is older than ``days``."""
    try:
        cutoff = datetime.now() - timedelta(days=max(1, int(days)))
        result = user_collection.delete_many({"last_active": {"$lt": cutoff}})
        removed = getattr(result, "deleted_count", 0)
        _clear(get_user_stats)
        _clear(get_users_sessions)
        return removed
    except Exception as exc:
        print(f"Error deleting old users: {exc}")
        return 0


# --------------------------------------------------------------------- audit
@st.cache_data(ttl=15, show_spinner=False)
def get_audit_log(limit: int = 50) -> list[dict]:
    try:
        return list(audit_collection.find().sort("timestamp", -1).limit(limit))
    except Exception as exc:
        print(f"Error fetching audit log: {exc}")
        return []


def save_audit_log(action: str, user: str, status: str) -> None:
    try:
        audit_collection.insert_one(
            {
                "timestamp": datetime.now(pytz.timezone("Asia/Kolkata")),
                "action": action,
                "user": user,
                "status": status,
                "ip": _client_ip(),
            }
        )
        _clear(get_audit_log)
    except Exception as exc:
        print(f"Error saving audit log: {exc}")


# --------------------------------------------------------------------- feedback
@st.cache_data(ttl=30, show_spinner=False)
def get_feedback(limit: int = 50) -> list[dict]:
    try:
        return list(feedback_collection.find().sort("timestamp", -1).limit(limit))
    except Exception as exc:
        print(f"Error fetching feedback: {exc}")
        return []


def save_feedback(user_id: str, rating: str, comment: str = "") -> None:
    try:
        normalised = {"up": "positive", "down": "negative"}.get(
            str(rating).lower(), rating
        )
        feedback_collection.insert_one(
            {
                "user_id": user_id,
                "rating": normalised,
                "comment": comment,
                "timestamp": datetime.now(pytz.timezone("Asia/Kolkata")),
            }
        )
        _clear(get_feedback)
    except Exception as exc:
        print(f"Error saving feedback: {exc}")


# --------------------------------------------------------------------- FAQs
@st.cache_data(ttl=30, show_spinner=False)
def get_faq(limit: int = 100) -> list[dict]:
    try:
        return list(faq_collection.find().sort("usage_count", -1).limit(limit))
    except Exception as exc:
        print(f"Error fetching FAQs: {exc}")
        return []


def add_faq(question: str, answer: str, asked_by: str) -> bool:
    try:
        faq_collection.insert_one(
            {
                "question": question,
                "answer": answer,
                "asked_by": asked_by,
                "created_at": datetime.now(pytz.timezone("Asia/Kolkata")),
                "usage_count": 0,
            }
        )
        _clear(get_faq)
        return True
    except Exception as exc:
        print(f"Error adding FAQ: {exc}")
        return False


def delete_faq(faq_id) -> bool:
    if faq_id is None:
        return False
    try:
        result = faq_collection.delete_one({"_id": faq_id})
        deleted = getattr(result, "deleted_count", 0) > 0
        if deleted:
            _clear(get_faq)
        return deleted
    except Exception as exc:
        print(f"Error deleting FAQ: {exc}")
        return False


# --------------------------------------------------------------------- export
def export_chat_data(format: str = "csv") -> str | None:
    """Export recent chat history. Kept bounded so the UI stays responsive."""
    try:
        chats = get_chat_history(limit=1000)
        if format == "csv":
            import csv
            import io

            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(
                [
                    "timestamp",
                    "user_id",
                    "user_message",
                    "bot_response",
                    "course_inquiry",
                ]
            )
            for chat in chats:
                writer.writerow(
                    [
                        chat.get("timestamp"),
                        chat.get("user_id"),
                        chat.get("user_message"),
                        chat.get("bot_response"),
                        chat.get("course_inquiry"),
                    ]
                )
            return output.getvalue()
        if format == "json":
            return json.dumps(
                [{k: v for k, v in c.items() if k != "_id"} for c in chats],
                indent=2,
                default=str,
            )
        return None
    except Exception as exc:
        print(f"Error exporting chat data: {exc}")
        return None


# --------------------------------------------------------------------- settings
def _as_float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _default_model_config() -> dict:
    host = os.getenv("OLLAMA_HOST") or _secret("OLLAMA_HOST", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL") or _secret("OLLAMA_MODEL", "qwen3:1.7b")
    return {
        "ollama_host": host or "http://localhost:11434",
        "ollama_model": model or "qwen3:1.7b",
        "temperature": _as_float(
            os.getenv("TEMPERATURE") or _secret("TEMPERATURE", "0.4"), 0.4
        ),
        "max_tokens": _as_int(
            os.getenv("MAX_TOKENS") or _secret("MAX_TOKENS", "1000"), 1000
        ),
        "system_prompt": os.getenv("SYSTEM_PROMPT")
        or _secret(
            "SYSTEM_PROMPT", "You are a helpful university admission counselor chatbot."
        ),
        "welcome_message": (
            "Hello! I'm Campus University's admissions assistant. I can help you "
            "explore our courses, fees, and admission requirements."
        ),
        "example_questions": [
            "What programs do you offer?",
            "What is the B.Tech fee structure?",
            "How do I apply for admission?",
            "Are scholarships available?",
        ],
        "faq_injection": True,
    }


@st.cache_data(ttl=30, show_spinner=False)
def get_model_config() -> dict:
    """Current assistant settings, merged with safe defaults."""
    config = _default_model_config()
    try:
        stored = model_config_collection.find_one()
        if stored:
            stored.pop("_id", None)
            config.update({k: v for k, v in stored.items() if v is not None})
    except Exception as exc:
        print(f"Error fetching model config: {exc}")
    return config


def update_model_config(new_config: dict) -> bool:
    """Merge settings into the single config document and invalidate cache."""
    try:
        merged = dict(get_model_config())
        merged.update(new_config)
        merged.pop("_id", None)
        model_config_collection.update_one({}, {"$set": merged}, upsert=True)
        _clear(get_model_config)
        return True
    except Exception as exc:
        print(f"Error updating model config: {exc}")
        return False
