"""SQLite persistence for the research workspace.

Module 3 persisted interview memory only; every other workspace object lived
in Streamlit session state and was lost on refresh. This repository stores
users, research artifacts and the activity log in the same SQLite database
(``database/synthetic_users.db``) next to Module 3's ``user_memories`` table.

Schema
------
users       one row per synthetic user; full profile as a JSON payload
artifacts   research outputs (interviews, journeys, agent runs, focus groups,
            experiments, pricing studies, funnel runs, ML runs) keyed by kind
activities  human-readable audit log of workspace actions
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from modules.module3 import DB_PATH

ARTIFACT_KINDS = (
    "interview",
    "journey",
    "agent_run",
    "focus_group",
    "experiment",
    "pricing_study",
    "funnel_run",
    "ml_run",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


class WorkspaceRepository:
    """Small repository over SQLite; every method opens a short-lived connection."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id    TEXT PRIMARY KEY,
                    name       TEXT NOT NULL,
                    segment    TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload    TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS artifacts (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind       TEXT NOT NULL,
                    user_id    TEXT,
                    created_at TEXT NOT NULL,
                    payload    TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_artifacts_kind ON artifacts(kind);
                CREATE INDEX IF NOT EXISTS idx_artifacts_user ON artifacts(user_id);
                CREATE TABLE IF NOT EXISTS activities (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    title      TEXT NOT NULL,
                    detail     TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

    # ------------------------------------------------------------------ users
    def upsert_users(self, users: Iterable[dict[str, Any]]) -> int:
        rows = []
        now = utc_now()
        for user in users:
            if not isinstance(user, dict) or not user.get("user_id"):
                raise ValueError("Every user must be a dictionary with a user_id.")
            rows.append((
                str(user["user_id"]),
                str(user.get("name") or "Synthetic user"),
                user.get("customer_segment"),
                str(user.get("created_at") or now),
                now,
                _dumps(user),
            ))
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO users (user_id, name, segment, created_at, updated_at, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    name = excluded.name,
                    segment = excluded.segment,
                    updated_at = excluded.updated_at,
                    payload = excluded.payload
                """,
                rows,
            )
        return len(rows)

    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM users ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def delete_users(self, user_ids: Iterable[str]) -> int:
        ids = [str(user_id) for user_id in user_ids]
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self._connect() as connection:
            cursor = connection.execute(f"DELETE FROM users WHERE user_id IN ({placeholders})", ids)
            connection.execute(f"DELETE FROM artifacts WHERE user_id IN ({placeholders})", ids)
            if self._has_table(connection, "user_memories"):
                connection.execute(f"DELETE FROM user_memories WHERE user_id IN ({placeholders})", ids)
        return cursor.rowcount

    # -------------------------------------------------------------- artifacts
    def add_artifact(self, kind: str, payload: dict[str, Any], user_id: str | None = None) -> int:
        if kind not in ARTIFACT_KINDS:
            raise ValueError(f"Unknown artifact kind: {kind}")
        if not isinstance(payload, dict):
            raise ValueError("Artifact payload must be a dictionary.")
        created_at = str(payload.get("created_at") or utc_now())
        payload = {**payload, "created_at": created_at}
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO artifacts (kind, user_id, created_at, payload) VALUES (?, ?, ?, ?)",
                (kind, str(user_id) if user_id else None, created_at, _dumps(payload)),
            )
        return int(cursor.lastrowid)

    def add_artifacts(self, kind: str, payloads: Iterable[dict[str, Any]]) -> int:
        count = 0
        for payload in payloads:
            self.add_artifact(kind, payload, payload.get("user_id"))
            count += 1
        return count

    def list_artifacts(self, kind: str, limit: int | None = None) -> list[dict[str, Any]]:
        if kind not in ARTIFACT_KINDS:
            raise ValueError(f"Unknown artifact kind: {kind}")
        query = "SELECT id, payload FROM artifacts WHERE kind = ? ORDER BY id ASC"
        params: tuple[Any, ...] = (kind,)
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        items = [{**json.loads(row["payload"]), "artifact_id": row["id"]} for row in rows]
        return items[-limit:] if limit else items

    def artifact_counts(self) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT kind, COUNT(*) AS total FROM artifacts GROUP BY kind"
            ).fetchall()
        counts = {kind: 0 for kind in ARTIFACT_KINDS}
        counts.update({row["kind"]: row["total"] for row in rows})
        return counts

    # ------------------------------------------------------------- activities
    def log_activity(self, title: str, detail: str = "") -> None:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Activity title cannot be empty.")
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO activities (title, detail, created_at) VALUES (?, ?, ?)",
                (title.strip(), str(detail), utc_now()),
            )

    def list_activities(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT title, detail, created_at FROM activities ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    # ----------------------------------------------------------- maintenance
    @staticmethod
    def _has_table(connection: sqlite3.Connection, name: str) -> bool:
        return connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone() is not None

    def stats(self) -> dict[str, Any]:
        with self._connect() as connection:
            users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            activities = connection.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
            memories = (
                connection.execute("SELECT COUNT(*) FROM user_memories").fetchone()[0]
                if self._has_table(connection, "user_memories") else 0
            )
        size = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "users": users,
            "activities": activities,
            "memories": memories,
            "artifacts": self.artifact_counts(),
            "db_path": str(self.db_path),
            "db_size_kb": round(size / 1024, 1),
        }

    def reset_workspace(self, include_memory: bool = True) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM users")
            connection.execute("DELETE FROM artifacts")
            connection.execute("DELETE FROM activities")
            if include_memory and self._has_table(connection, "user_memories"):
                connection.execute("DELETE FROM user_memories")
