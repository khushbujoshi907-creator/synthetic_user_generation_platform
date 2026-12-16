"""Session state backed by SQLite persistence.

Pages read lists from ``st.session_state`` (fast, reactive) and write via the
helpers below, which update the session *and* the database, so the
workspace survives browser refreshes and server restarts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
import streamlit as st

from modules.storage import WorkspaceRepository

# session key -> artifact kind in the database
ARTIFACT_KEYS = {
    "interviews": "interview",
    "journeys": "journey",
    "multi_agent_runs": "agent_run",
    "focus_groups": "focus_group",
    "experiments": "experiment",
    "pricing_studies": "pricing_study",
    "funnel_runs": "funnel_run",
    "ml_runs": "ml_run",
}


@st.cache_resource
def repository() -> WorkspaceRepository:
    return WorkspaceRepository()


def _display_time(value: Any) -> str:
    stamp = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(stamp):
        return ""
    return stamp.tz_convert(datetime.now().astimezone().tzinfo).strftime("%b %d, %H:%M")


def _load_activities() -> list[dict[str, Any]]:
    return [
        {**item, "time": _display_time(item["created_at"])}
        for item in repository().list_activities(limit=100)
    ]


def init_state(force: bool = False) -> None:
    """Load the persisted workspace into the session once per session."""
    if st.session_state.get("_workspace_loaded") and not force:
        return
    repo = repository()
    st.session_state["users"] = repo.list_users()
    for key, kind in ARTIFACT_KEYS.items():
        st.session_state[key] = repo.list_artifacts(kind)
    st.session_state["activities"] = _load_activities()
    st.session_state["_workspace_loaded"] = True


def log_activity(title: str, detail: str = "") -> None:
    repository().log_activity(title, detail)
    st.session_state["activities"].insert(0, {
        "title": title, "detail": detail,
        "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
        "time": datetime.now().astimezone().strftime("%b %d, %H:%M"),
    })


def add_users(users: list[dict[str, Any]], source: str) -> list[dict[str, Any]]:
    """Persist new users plus their initial interview responses."""
    if not users:
        return []
    repository().upsert_users(users)
    st.session_state["users"] = users + st.session_state["users"]
    initial = [
        {**user["interview"], "user_name": user.get("name", "Synthetic user"),
         "created_at": user.get("created_at"), "source": user["interview"].get("source", "rule-based")}
        for user in users if user.get("interview")
    ]
    add_artifacts("interviews", initial)
    log_activity(f"Added {len(users)} synthetic user(s)", source)
    return users


def update_user(user: dict[str, Any]) -> None:
    repository().upsert_users([user])
    for index, existing in enumerate(st.session_state["users"]):
        if existing.get("user_id") == user.get("user_id"):
            st.session_state["users"][index] = user
            break


def delete_users(user_ids: list[str]) -> int:
    ids = set(map(str, user_ids))
    deleted = repository().delete_users(ids)
    st.session_state["users"] = [u for u in st.session_state["users"] if str(u.get("user_id")) not in ids]
    for key in ARTIFACT_KEYS:
        st.session_state[key] = [
            item for item in st.session_state[key] if str(item.get("user_id")) not in ids
        ]
    log_activity(f"Deleted {deleted} synthetic user(s)", "User profiles, their memory and per-user artifacts removed")
    return deleted


def add_artifacts(key: str, payloads: list[dict[str, Any]]) -> None:
    if not payloads:
        return
    kind = ARTIFACT_KEYS[key]
    repo = repository()
    stored = []
    for payload in payloads:
        payload = {**payload, "created_at": payload.get("created_at") or pd.Timestamp.now(tz="UTC").isoformat()}
        artifact_id = repo.add_artifact(kind, payload, payload.get("user_id"))
        stored.append({**payload, "artifact_id": artifact_id})
    st.session_state[key].extend(stored)


def add_artifact(key: str, payload: dict[str, Any]) -> dict[str, Any]:
    add_artifacts(key, [payload])
    return st.session_state[key][-1]


def reset_workspace(include_memory: bool = True) -> None:
    repository().reset_workspace(include_memory=include_memory)
    for key in list(st.session_state.keys()):
        if not key.startswith("_theme"):
            del st.session_state[key]
    init_state(force=True)
