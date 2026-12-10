"""M08 Smart Roadside Display: warning delivery, expiry and ACK.

Stores active warnings, serves the latest non-expired warning to the
roadside display, and records render ACKs from the display.

Warning schema (shared contract):
    event_id    – UUID string
    sequence    – positive integer
    created_at  – UTC ISO 8601
    expires_at  – UTC ISO 8601, later than created_at
    junction_id – non-empty string
    camera_id   – non-empty string
    state       – "caution" or "conflict"
    reasons     – non-empty string array

Product rules:
    - Same amber AWAS MOTOSIKAL message for early caution and predicted
      conflict; only the dashboard distinguishes risk.
    - No green or "safe" state.
    - Expired or stale warnings are never rendered.
    - An absence of warnings must not be inferred as clearance.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

DB_PATH = Path(os.environ.get("MOTO360_DB", "moto360.sqlite3"))
DEFAULT_TTL_SECONDS = 10.0


def _connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    # Write-ahead log: readers (display polls) no longer block the writer, and a
    # commit no longer waits for a full fsync. Measured in validation/latency_stress.py.
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute(
        "CREATE TABLE IF NOT EXISTS warnings ("
        "event_id TEXT NOT NULL UNIQUE, "
        "sequence INTEGER PRIMARY KEY AUTOINCREMENT, "
        "created_at TEXT NOT NULL, expires_at TEXT NOT NULL, "
        "junction_id TEXT NOT NULL, camera_id TEXT NOT NULL, "
        "state TEXT NOT NULL, reasons TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS acks ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "event_id TEXT NOT NULL, rendered_at TEXT NOT NULL, "
        "acknowledged_at TEXT NOT NULL)"
    )
    return db


def deliver_warning(
    junction_id: str,
    camera_id: str,
    state: str,
    reasons: list[str],
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """Store a new warning and return its envelope."""
    if state not in ("caution", "conflict"):
        raise ValueError("state must be 'caution' or 'conflict'")
    if not reasons:
        raise ValueError("reasons must be a non-empty array")
    now = datetime.now(UTC)
    created_at = now.isoformat()
    expires_at = datetime.fromtimestamp(now.timestamp() + ttl_seconds, tz=UTC).isoformat()
    event_id = str(uuid4())
    with closing(_connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO warnings (event_id, created_at, expires_at, junction_id, camera_id, state, reasons) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (event_id, created_at, expires_at, junction_id, camera_id, state, json.dumps(reasons)),
        )
        row = db.execute("SELECT * FROM warnings WHERE sequence = ?", (cursor.lastrowid,)).fetchone()
    return _serialize_warning(row)


def _serialize_warning(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "event_id": row["event_id"],
        "sequence": row["sequence"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "junction_id": row["junction_id"],
        "camera_id": row["camera_id"],
        "state": row["state"],
        "reasons": json.loads(row["reasons"]),
    }


def current_warning(camera_id: str | None = None) -> dict[str, Any] | None:
    """Return the latest non-expired warning, or None."""
    now = datetime.now(UTC).isoformat()
    with closing(_connect()) as db:
        row = db.execute(
            "SELECT * FROM warnings WHERE expires_at > ? AND (? IS NULL OR camera_id = ?) "
            "ORDER BY sequence DESC LIMIT 1",
            (now, camera_id, camera_id),
        ).fetchone()
    if row is None:
        return None
    return _serialize_warning(row)


def get_warning(event_id: str) -> dict[str, Any] | None:
    """Return one warning by id, expired or not."""
    with closing(_connect()) as db:
        row = db.execute("SELECT * FROM warnings WHERE event_id = ?", (event_id,)).fetchone()
    return _serialize_warning(row) if row else None


def acknowledge(event_id: str, rendered_at: str) -> dict[str, Any]:
    """Record a render ACK from the display."""
    ack_at = datetime.now(UTC).isoformat()
    with closing(_connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO acks (event_id, rendered_at, acknowledged_at) VALUES (?, ?, ?)",
            (event_id, rendered_at, ack_at),
        )
        row = db.execute("SELECT * FROM acks WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return {"id": row["id"], "event_id": row["event_id"], "rendered_at": row["rendered_at"], "acknowledged_at": row["acknowledged_at"]}


def list_acks(event_id: str | None = None) -> list[dict[str, Any]]:
    with closing(_connect()) as db:
        if event_id:
            rows = db.execute("SELECT * FROM acks WHERE event_id = ? ORDER BY id", (event_id,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM acks ORDER BY id DESC LIMIT 100").fetchall()
    return [
        {"id": r["id"], "event_id": r["event_id"], "rendered_at": r["rendered_at"], "acknowledged_at": r["acknowledged_at"]}
        for r in rows
    ]


def is_expired(warning: dict[str, Any], *, now: datetime | None = None) -> bool:
    """Check whether a warning has expired."""
    try:
        expires = datetime.fromisoformat(warning["expires_at"])
        return (now if now is not None else datetime.now(UTC)) >= expires
    except (KeyError, ValueError):
        return True
