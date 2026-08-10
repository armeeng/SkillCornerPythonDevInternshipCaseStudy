"""Local, file-based event log for the Admin bonus page.

A single SQLite file under data/ -- no external service, so it stays
inside the project's self-contained constraint, while still giving real
persistence across sessions (unlike st.session_state, which is scoped to
one browser tab and resets on reload).

Every Streamlit widget interaction reruns the whole page script top to
bottom, so a naive `log_event()` call at the top of a page would log a new
"page view" on every filter tweak. The `*_once` helpers below de-duplicate
against st.session_state so each event fires once per session per distinct
thing (once per page visited, once per player opened, once per comparison
set), which is what "engagement" actually means here -- not a raw rerun
counter.
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "engagement.db"
_SESSION_KEY = "_telemetry_session_id"


@st.cache_resource
def _connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            ts TEXT NOT NULL,
            event_type TEXT NOT NULL,
            page TEXT NOT NULL,
            metadata TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _session_id() -> str:
    if _SESSION_KEY not in st.session_state:
        st.session_state[_SESSION_KEY] = uuid.uuid4().hex[:12]
    return st.session_state[_SESSION_KEY]


def log_event(event_type: str, page: str, **metadata) -> None:
    conn = _connection()
    conn.execute(
        "INSERT INTO events (session_id, ts, event_type, page, metadata) VALUES (?, ?, ?, ?, ?)",
        (_session_id(), datetime.now(timezone.utc).isoformat(), event_type, page,
         json.dumps(metadata)),
    )
    conn.commit()


def log_page_view_once(page: str) -> None:
    """One event the first time this browser session lands on `page`."""
    key = f"_telemetry_seen_page_{page}"
    if not st.session_state.get(key):
        st.session_state[key] = True
        log_event("page_view", page)


def log_change_once(dedupe_key: str, event_type: str, page: str, **metadata) -> None:
    """Logs only when `metadata` differs from the last call with this same
    `dedupe_key` in this session -- e.g. opening player A's depth view,
    then B's, then A's again logs three events, but re-running the script
    while A's view is already open (any widget touch on that page) logs
    nothing new."""
    state_key = f"_telemetry_last_{dedupe_key}"
    fingerprint = json.dumps(metadata, sort_keys=True, default=str)
    if st.session_state.get(state_key) != fingerprint:
        st.session_state[state_key] = fingerprint
        log_event(event_type, page, **metadata)


@st.cache_data(ttl=5)
def load_events() -> pd.DataFrame:
    conn = _connection()
    df = pd.read_sql_query("SELECT * FROM events ORDER BY ts", conn)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"])
    meta = pd.json_normalize(df["metadata"].apply(json.loads)).add_prefix("meta_")
    return pd.concat([df.drop(columns=["metadata"]), meta], axis=1)
