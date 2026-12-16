"""Shared limits for every demo app that spends the one free Gemini key on this server.

One SQLite file (bind-mounted into each app's container at /quota) holds the counts, so the limits
hold across apps and containers. Standard library only; copy this file into an app as is.

Three limits:
  - per app, per day: at most `daily_cap` Gemini calls (UTC day);
  - all apps together, per minute: at most `global_per_min` calls (the free tier allows 15);
  - per visitor IP, per app: at most `ip_per_hour` and `ip_per_day` visitor actions that lead to Gemini calls.

Use:
    guard = Guard.from_env("discharge")          # QUOTA_DB, <APP>_DAILY_CAP, ... from the environment
    ok, msg = guard.visitor(ip)                  # before starting work for a visitor
    ok, msg, wait = guard.call()                 # right before each Gemini request
When ok is False, show msg ("demo busy, try later" wording) and do not call Gemini.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import time
from dataclasses import dataclass

BUSY_DAY = ("This demo has used its share of the free AI quota for today. "
            "Please try again tomorrow.")
BUSY_MINUTE = ("The demos on this server are busy right now (shared free AI quota). "
               "Please try again in a minute.")
BUSY_IP_HOUR = ("You've reached this demo's limit for the hour. "
                "Please try again in an hour.")
BUSY_IP_DAY = ("You've reached this demo's limit for today. "
               "Please come back tomorrow.")
BUSY_CHECK = ("The demo can't check its shared AI limits right now, so it is not using the AI. "
              "Please try again later.")

log = logging.getLogger("gemini_guard")


def client_ip(forwarded_for: str | None, peer: str | None) -> str:
    """The visitor's address: the first X-Forwarded-For entry (Caddy sets it), else the socket peer."""
    first = (forwarded_for or "").split(",")[0].strip()
    return (first or peer or "?")[:64]

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (app TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS calls_ts ON calls (ts);
CREATE INDEX IF NOT EXISTS calls_app_ts ON calls (app, ts);
CREATE TABLE IF NOT EXISTS visits (app TEXT NOT NULL, ip TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS visits_key ON visits (app, ip, ts);
"""


def _pacific_offset(now: float) -> float:
    """Seconds to add to UTC for Pacific time, where Google resets its daily free quota."""
    try:
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(now, timezone.utc).astimezone(ZoneInfo("America/Los_Angeles")).utcoffset().total_seconds()
    except Exception:  # no time zone data in the image: Pacific standard time
        return -8 * 3600


def day_start(now: float) -> float:
    """Start of the Pacific-time day containing `now` (Google's free-tier day)."""
    off = _pacific_offset(now)
    return now - ((now + off) % 86400)


@dataclass
class Guard:
    db_path: str
    app: str
    daily_cap: int = 200
    global_per_min: int = 15      # Gemini free tier: 15 requests a minute per project (gemini-3.5-flash-lite)
    global_per_day: int = 500     # ... and 500 a day, all apps together
    ip_per_hour: int = 10
    ip_per_day: int = 30
    clock: object = time.time

    @classmethod
    def from_env(cls, app: str, **defaults) -> "Guard":
        key = app.upper().replace("-", "_")

        def num(name, default):
            v = os.getenv(f"{key}_{name}") or os.getenv(f"GEMINI_{name}")
            return int(v) if v else default

        return cls(db_path=os.getenv("QUOTA_DB", "/quota/gemini.db"), app=app,
                   daily_cap=num("DAILY_CAP", defaults.get("daily_cap", 200)),
                   global_per_min=num("GLOBAL_PER_MIN", defaults.get("global_per_min", 15)),
                   global_per_day=num("GLOBAL_PER_DAY", defaults.get("global_per_day", 500)),
                   ip_per_hour=num("IP_PER_HOUR", defaults.get("ip_per_hour", 10)),
                   ip_per_day=num("IP_PER_DAY", defaults.get("ip_per_day", 30)))

    def _db(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        con.execute("PRAGMA busy_timeout=10000")
        con.executescript(SCHEMA)
        try:  # apps run as different users; SQLite gives its journal the same mode as the file
            if os.stat(self.db_path).st_mode & 0o666 != 0o666:
                os.chmod(self.db_path, 0o666)
        except OSError:
            pass
        return con

    def call(self) -> tuple[bool, str, float]:
        """Reserve one Gemini call. Returns (ok, message, seconds to wait before retrying).
        If the quota file cannot be used, refuse (fail closed): the caller answers without Gemini."""
        try:
            return self._call()
        except (sqlite3.Error, OSError) as e:
            log.warning("quota file %s unusable (%s): refusing the Gemini call", self.db_path, e)
            return False, BUSY_CHECK, 60.0

    def call_wait(self, max_wait: float = 20.0, sleep=time.sleep) -> tuple[bool, str]:
        """call(), waiting out the all-apps minute cap for up to max_wait seconds. The daily cap never waits."""
        waited = 0.0
        while True:
            ok, msg, wait = self.call()
            if ok or msg != BUSY_MINUTE or waited + wait > max_wait:
                return ok, msg
            sleep(wait)
            waited += wait

    def _call(self) -> tuple[bool, str, float]:
        now = self.clock()
        con = self._db()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM calls WHERE ts < ?", (now - 2 * 86400,))
            used_today = con.execute("SELECT COUNT(*) FROM calls WHERE app = ? AND ts >= ?",
                                     (self.app, day_start(now))).fetchone()[0]
            all_today = con.execute("SELECT COUNT(*) FROM calls WHERE ts >= ?", (day_start(now),)).fetchone()[0]
            if used_today >= self.daily_cap or all_today >= self.global_per_day:
                con.execute("COMMIT")
                return False, BUSY_DAY, day_start(now) + 86400 - now
            recent = con.execute("SELECT ts FROM calls WHERE ts > ? ORDER BY ts", (now - 60,)).fetchall()
            if len(recent) >= self.global_per_min:
                con.execute("COMMIT")
                return False, BUSY_MINUTE, max(0.5, recent[0][0] + 60 - now)
            con.execute("INSERT INTO calls (app, ts) VALUES (?, ?)", (self.app, now))
            con.execute("COMMIT")
            return True, "", 0.0
        except BaseException:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        finally:
            con.close()

    def visitor(self, ip: str) -> tuple[bool, str]:
        """Count one visitor action (a question, a task, a session) for this IP, or refuse it.
        If the quota file cannot be used, refuse (fail closed)."""
        try:
            return self._visitor(ip)
        except (sqlite3.Error, OSError) as e:
            log.warning("quota file %s unusable (%s): refusing the visitor action", self.db_path, e)
            return False, BUSY_CHECK

    def _visitor(self, ip: str) -> tuple[bool, str]:
        now = self.clock()
        ip = (ip or "?")[:64]
        con = self._db()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM visits WHERE ts < ?", (now - 2 * 86400,))
            hour = con.execute("SELECT COUNT(*) FROM visits WHERE app = ? AND ip = ? AND ts > ?",
                               (self.app, ip, now - 3600)).fetchone()[0]
            day = con.execute("SELECT COUNT(*) FROM visits WHERE app = ? AND ip = ? AND ts > ?",
                              (self.app, ip, now - 86400)).fetchone()[0]
            if day >= self.ip_per_day:
                con.execute("COMMIT")
                return False, BUSY_IP_DAY
            if hour >= self.ip_per_hour:
                con.execute("COMMIT")
                return False, BUSY_IP_HOUR
            con.execute("INSERT INTO visits (app, ip, ts) VALUES (?, ?, ?)", (self.app, ip, now))
            con.execute("COMMIT")
            return True, ""
        except BaseException:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        finally:
            con.close()

    def usage(self) -> dict:
        """Counts for a status page: this app's calls today and everyone's calls in the last minute."""
        now = self.clock()
        con = self._db()
        try:
            today = con.execute("SELECT COUNT(*) FROM calls WHERE app = ? AND ts >= ?",
                                (self.app, day_start(now))).fetchone()[0]
            minute = con.execute("SELECT COUNT(*) FROM calls WHERE ts > ?", (now - 60,)).fetchone()[0]
        finally:
            con.close()
        return {"app": self.app, "calls_today": today, "daily_cap": self.daily_cap,
                "all_apps_last_minute": minute, "global_per_min": self.global_per_min}
