"""Personalized Notification Manager — CSE 518 HCI research prototype.

A local-first prototype that lets users decide how notification categories
interrupt them. High=popup, Medium=sound, Low=silent inbox.
"""
from __future__ import annotations

import platform
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "notifications.db"

CATEGORIES = [
    "University", "Email", "Calendar", "Team messages", "Social media",
    "Shopping", "News", "Banking", "Other",
]
PRIORITIES = ("High", "Medium", "Low")
DELIVERY = {"High": "popup", "Medium": "sound", "Low": "silent"}
DEFAULTS = {
    "University": "High", "Email": "High", "Calendar": "Medium",
    "Team messages": "Medium", "Social media": "Low", "Shopping": "Low",
    "News": "Low", "Banking": "High", "Other": "Medium",
}

app = FastAPI(
    title="Personalized Notification Manager",
    description="A user-controlled notification prioritization prototype for CSE 518 HCI.",
    version="2.0.0",
)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    with connect_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS settings (
            category TEXT PRIMARY KEY,
            priority TEXT NOT NULL CHECK(priority IN ('High','Medium','Low')),
            updated_at TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            priority TEXT NOT NULL CHECK(priority IN ('High','Medium','Low')),
            delivery TEXT NOT NULL CHECK(delivery IN ('popup','sound','silent')),
            created_at TEXT NOT NULL,
            read INTEGER NOT NULL DEFAULT 0,
            simulated INTEGER NOT NULL DEFAULT 1
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notification_id INTEGER NOT NULL REFERENCES notifications(id) ON DELETE CASCADE,
            original_priority TEXT NOT NULL,
            corrected_priority TEXT NOT NULL,
            update_preference INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_notifications_priority ON notifications(priority)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_notifications_category ON notifications(category)")
        for category, priority in DEFAULTS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings(category,priority,updated_at) VALUES(?,?,?)",
                (category, priority, now_local()),
            )


def now_local() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


init_db()


class Incoming(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    source: str = Field(default="Demo", min_length=1, max_length=80)
    category: str = Field(default="Other", min_length=1, max_length=40)
    title: str = Field(default="New notification", min_length=1, max_length=160)
    message: str = Field(min_length=1, max_length=2000)
    simulated: bool = True

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Notification message cannot be empty")
        return value


class SettingUpdate(BaseModel):
    priority: Literal["High", "Medium", "Low"]


class FeedbackInput(BaseModel):
    corrected_priority: Literal["High", "Medium", "Low"]
    update_preference: bool = False


def get_priority(category: str) -> str:
    with connect_db() as conn:
        row = conn.execute("SELECT priority FROM settings WHERE category=?", (category,)).fetchone()
    return row["priority"] if row else DEFAULTS["Other"]


def mac_notify(title: str, message: str) -> None:
    if platform.system() != "Darwin":
        return
    # Pass content as argv rather than interpolating it into AppleScript source.
    script = 'on run argv\n display notification (item 2 of argv) with title (item 1 of argv)\nend run'
    try:
        subprocess.Popen(
            ["osascript", "-e", script, title[:160], message[:400]],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass


def mac_sound() -> None:
    if platform.system() != "Darwin":
        return
    try:
        subprocess.Popen(
            ["osascript", "-e", "beep 1"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass


def add_notification(item: Incoming) -> dict:
    category = item.category if item.category in CATEGORIES else "Other"
    priority = get_priority(category)
    delivery = DELIVERY[priority]
    created_at = now_local()
    with connect_db() as conn:
        cursor = conn.execute(
            """INSERT INTO notifications
            (source,category,title,message,priority,delivery,created_at,simulated)
            VALUES(?,?,?,?,?,?,?,?)""",
            (item.source, category, item.title, item.message, priority, delivery,
             created_at, int(item.simulated)),
        )
        notification_id = cursor.lastrowid
    if delivery == "popup":
        mac_notify(item.title, item.message)
    elif delivery == "sound":
        mac_sound()
    return {
        "id": notification_id, "category": category, "priority": priority,
        "delivery": delivery, "created_at": created_at,
    }


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": app.version, "database": "connected"}


@app.get("/api/settings")
def get_settings() -> dict:
    with connect_db() as conn:
        rows = conn.execute("SELECT category,priority FROM settings ORDER BY category").fetchall()
    return {row["category"]: row["priority"] for row in rows}


@app.put("/api/settings/{category}")
def update_setting(category: str, data: SettingUpdate) -> dict:
    if category not in CATEGORIES:
        raise HTTPException(status_code=404, detail="Unknown notification category")
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO settings(category,priority,updated_at) VALUES(?,?,?)
            ON CONFLICT(category) DO UPDATE SET priority=excluded.priority,updated_at=excluded.updated_at""",
            (category, data.priority, now_local()),
        )
    return {"ok": True, "category": category, "priority": data.priority,
            "delivery": DELIVERY[data.priority]}


@app.post("/api/notifications")
def create_notification(item: Incoming) -> dict:
    return add_notification(item)


@app.get("/api/notifications")
def list_notifications(
    limit: int = Query(default=100, ge=1, le=500),
    priority: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    unread_only: bool = False,
) -> list[dict]:
    if priority and priority not in PRIORITIES:
        raise HTTPException(status_code=400, detail="Priority must be High, Medium, or Low")
    if category and category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Unknown category")
    clauses, params = [], []
    if priority:
        clauses.append("priority=?"); params.append(priority)
    if category:
        clauses.append("category=?"); params.append(category)
    if unread_only:
        clauses.append("read=0")
    if search and search.strip():
        clauses.append("(title LIKE ? OR message LIKE ? OR source LIKE ?)")
        term = f"%{search.strip()}%"; params.extend([term, term, term])
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM notifications{where} ORDER BY id DESC LIMIT ?",
            (*params, limit),
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/notifications/{notification_id}/read")
def mark_read(notification_id: int) -> dict:
    with connect_db() as conn:
        cursor = conn.execute("UPDATE notifications SET read=1 WHERE id=?", (notification_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"ok": True, "id": notification_id}


@app.post("/api/notifications/{notification_id}/feedback")
def submit_feedback(notification_id: int, data: FeedbackInput) -> dict:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT category,priority FROM notifications WHERE id=?", (notification_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Notification not found")
        conn.execute(
            """INSERT INTO feedback(notification_id,original_priority,corrected_priority,
            update_preference,created_at) VALUES(?,?,?,?,?)""",
            (notification_id, row["priority"], data.corrected_priority,
             int(data.update_preference), now_local()),
        )
        if data.update_preference:
            conn.execute(
                """UPDATE settings SET priority=?,updated_at=? WHERE category=?""",
                (data.corrected_priority, now_local(), row["category"]),
            )
    return {"ok": True, "original_priority": row["priority"],
            "corrected_priority": data.corrected_priority,
            "preference_updated": data.update_preference}


@app.delete("/api/notifications")
def clear_notifications() -> dict:
    with connect_db() as conn:
        conn.execute("DELETE FROM feedback")
        conn.execute("DELETE FROM notifications")
    return {"ok": True}


@app.get("/api/stats")
def stats() -> dict:
    with connect_db() as conn:
        totals = conn.execute(
            "SELECT priority,COUNT(*) AS count FROM notifications GROUP BY priority"
        ).fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE read=0").fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
        feedback_count = conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
        today = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE date(created_at)=date('now','localtime')"
        ).fetchone()[0]
    counts = {priority: 0 for priority in PRIORITIES}
    counts.update({row["priority"]: row["count"] for row in totals})
    return {**counts, "total": total, "unread": unread,
            "feedback": feedback_count, "today": today}


@app.post("/api/demo/seed")
def seed_demo() -> dict:
    examples = [
        ("University", "Assignment deadline", "Your CSE assignment is due tonight at 11:59 PM."),
        ("Banking", "Unusual account activity", "A new sign-in was detected on your account."),
        ("Calendar", "Project meeting", "Your project meeting starts in 30 minutes."),
        ("Team messages", "Team update", "Your teammate shared an update about the project."),
        ("Shopping", "Weekend sale", "Get 40% off selected products this weekend."),
        ("Social media", "New follower", "Someone started following your profile."),
        ("News", "Daily digest", "Here are today's top technology headlines."),
        ("Email", "Professor message", "Your professor sent a message about office hours."),
    ]
    created = [add_notification(Incoming(source=category, category=category,
                title=title, message=message, simulated=True))
               for category, title, message in examples]
    return {"created": len(created), "notifications": created}


@app.post("/api/webhook")
async def webhook(request: Request) -> dict:
    try:
        payload = await request.json()
        payload["simulated"] = False
        item = Incoming(**payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid webhook payload: {exc}") from exc
    return add_notification(item)


@app.get("/api/integrations")
def integrations() -> dict:
    return {
        "webhook": "POST /api/webhook",
        "google": "Optional Gmail and Google Calendar read-only polling adapter",
        "platform_note": "Arbitrary third-party desktop notifications are not automatically intercepted.",
    }


@app.post("/api/integrations/google/poll")
def google_poll() -> dict:
    try:
        from integrations.gmail_calendar import poll_google
        return poll_google(add_notification, Incoming)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google integration error: {exc}") from exc
