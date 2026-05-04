"""
SQLite persistence — health logs, issue history, alert dedup, repair records.
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta

import aiosqlite

log = logging.getLogger("memory")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "theitguy.db")


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS health_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            score       INTEGER,
            cpu         REAL,
            ram         REAL,
            disk        REAL,
            temps       REAL,
            repairs_done TEXT
        );

        CREATE TABLE IF NOT EXISTS issues_found (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            issue_id    TEXT,
            severity    TEXT,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS alerts_sent (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            issue_id    TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS repairs_done (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            action      TEXT,
            result      TEXT,
            bytes_freed INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS error_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            error       TEXT,
            source      TEXT,
            resolved    INTEGER DEFAULT 0
        );
        """)
        await db.commit()
    log.info("Database initialised at %s", DB_PATH)


async def log_health_score(score: int, snapshot: dict = None):
    now = datetime.utcnow().isoformat()
    cpu  = snapshot.get("cpu", {}).get("usage") if snapshot else None
    ram  = snapshot.get("memory", {}).get("percent") if snapshot else None
    disks = snapshot.get("disk", []) if snapshot else []
    disk  = disks[0]["percent"] if disks else None
    temps = snapshot.get("temps", []) if snapshot else []
    temp  = max((t["celsius"] for t in temps), default=None)

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO health_log (timestamp, score, cpu, ram, disk, temps) VALUES (?,?,?,?,?,?)",
            (now, score, cpu, ram, disk, temp),
        )
        await db.commit()


async def get_latest_health_score() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT score FROM health_log ORDER BY id DESC LIMIT 1"
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else 75


async def get_health_log(days: int = 7) -> list:
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """SELECT timestamp, score, cpu, ram, disk, temps, repairs_done
               FROM health_log
               WHERE timestamp > ?
               ORDER BY timestamp ASC""",
            (cutoff,),
        ) as cur:
            rows = await cur.fetchall()
    return [
        {
            "timestamp":    r[0],
            "score":        r[1],
            "cpu":          r[2],
            "ram":          r[3],
            "disk":         r[4],
            "temps":        r[5],
            "repairs_done": r[6],
        }
        for r in rows
    ]


async def recently_alerted(issue_id: str, within_minutes: int = 60) -> bool:
    cutoff = (datetime.utcnow() - timedelta(minutes=within_minutes)).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id FROM alerts_sent WHERE issue_id=? AND timestamp>?",
            (issue_id, cutoff),
        ) as cur:
            return await cur.fetchone() is not None


async def log_alert(issue_id: str):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO alerts_sent (timestamp, issue_id) VALUES (?,?)",
            (now, issue_id),
        )
        await db.commit()


async def log_repair(action: str, result: str, bytes_freed: int = 0):
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO repairs_done (timestamp, action, result, bytes_freed) VALUES (?,?,?,?)",
            (now, action, result, bytes_freed),
        )
        await db.commit()


async def get_repair_history() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT timestamp, action, result, bytes_freed FROM repairs_done ORDER BY id DESC LIMIT 50"
        ) as cur:
            rows = await cur.fetchall()
    return [
        {"timestamp": r[0], "action": r[1], "result": r[2], "bytes_freed": r[3]}
        for r in rows
    ]

