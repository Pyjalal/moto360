"""M01 Operator incident response workflow.

Creates incidents from warnings, supports classification (actual incident,
near miss, false alert, uncertain evidence), owner assignment, action
recording, and closure. Every state change is persisted as an audit-trail
entry in the event store.

Product rule: the roadside caution never waits on any operator action.
Incident management is a post-hoc review tool, not a dispatch system.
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

CLASSIFICATIONS = ("actual-incident", "near-miss", "false-alert", "uncertain")


def _connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS incidents ("
        "incident_id TEXT NOT NULL UNIQUE, "
        "warning_event_id TEXT, "
        "junction_id TEXT NOT NULL, camera_id TEXT NOT NULL, "
        "risk_level TEXT NOT NULL, "
        "state TEXT NOT NULL DEFAULT 'open', "
        "classification TEXT, "
        "owner TEXT, "
        "outcome TEXT, "
        "created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, "
        "ack_status TEXT NOT NULL DEFAULT 'pending', "
        "snapshot TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS incident_events ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "incident_id TEXT NOT NULL, "
        "event_type TEXT NOT NULL, "
        "recorded_at TEXT NOT NULL, "
        "actor TEXT, "
        "detail TEXT NOT NULL)"
    )
    return db


def create_incident(
    junction_id: str,
    camera_id: str,
    risk_level: str,
    warning_event_id: str | None = None,
    ack_status: str = "pending",
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a new incident from a warning or prediction decision."""
    if risk_level not in ("caution", "conflict"):
        raise ValueError("risk_level must be 'caution' or 'conflict'")
    now = datetime.now(UTC).isoformat()
    incident_id = str(uuid4())
    with closing(_connect()) as db, db:
        db.execute(
            "INSERT INTO incidents "
            "(incident_id, warning_event_id, junction_id, camera_id, risk_level, "
            "state, classification, owner, outcome, created_at, updated_at, ack_status, snapshot) "
            "VALUES (?, ?, ?, ?, ?, 'open', NULL, NULL, NULL, ?, ?, ?, ?)",
            (
                incident_id, warning_event_id, junction_id, camera_id, risk_level,
                now, now, ack_status, json.dumps(snapshot) if snapshot else None,
            ),
        )
        _log_event(db, incident_id, "created", now, detail=f"Incident created from {risk_level}")
    return get_incident(incident_id)  # type: ignore[return-value]


def classify_incident(incident_id: str, classification: str, actor: str | None = None) -> dict[str, Any]:
    """Classify an incident as actual-incident, near-miss, false-alert, or uncertain."""
    if classification not in CLASSIFICATIONS:
        raise ValueError(f"classification must be one of {CLASSIFICATIONS}")
    now = datetime.now(UTC).isoformat()
    with closing(_connect()) as db, db:
        row = db.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if row is None:
            raise KeyError("Incident not found")
        db.execute(
            "UPDATE incidents SET classification = ?, updated_at = ? WHERE incident_id = ?",
            (classification, now, incident_id),
        )
        _log_event(db, incident_id, "classified", now, actor, classification)
    return get_incident(incident_id)  # type: ignore[return-value]


def assign_owner(incident_id: str, owner: str, actor: str | None = None) -> dict[str, Any]:
    """Assign an owner to an incident."""
    now = datetime.now(UTC).isoformat()
    with closing(_connect()) as db, db:
        row = db.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if row is None:
            raise KeyError("Incident not found")
        db.execute(
            "UPDATE incidents SET owner = ?, updated_at = ? WHERE incident_id = ?",
            (owner, now, incident_id),
        )
        _log_event(db, incident_id, "assigned", now, actor, owner)
    return get_incident(incident_id)  # type: ignore[return-value]


def record_action(incident_id: str, action: str, actor: str | None = None) -> dict[str, Any]:
    """Record a free-text action on an incident."""
    now = datetime.now(UTC).isoformat()
    with closing(_connect()) as db, db:
        row = db.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if row is None:
            raise KeyError("Incident not found")
        db.execute(
            "UPDATE incidents SET updated_at = ? WHERE incident_id = ?",
            (now, incident_id),
        )
        _log_event(db, incident_id, "action", now, actor, action)
    return get_incident(incident_id)  # type: ignore[return-value]


def close_incident(incident_id: str, outcome: str, actor: str | None = None) -> dict[str, Any]:
    """Close an incident with an outcome summary."""
    now = datetime.now(UTC).isoformat()
    with closing(_connect()) as db, db:
        row = db.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if row is None:
            raise KeyError("Incident not found")
        db.execute(
            "UPDATE incidents SET state = 'closed', outcome = ?, updated_at = ? WHERE incident_id = ?",
            (outcome, now, incident_id),
        )
        _log_event(db, incident_id, "closed", now, actor, outcome)
    return get_incident(incident_id)  # type: ignore[return-value]


def list_incidents(state: str | None = None) -> list[dict[str, Any]]:
    """List incidents, optionally filtered by state."""
    with closing(_connect()) as db:
        if state:
            rows = db.execute(
                "SELECT * FROM incidents WHERE state = ? ORDER BY created_at DESC",
                (state,),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM incidents ORDER BY created_at DESC"
            ).fetchall()
    return [_serialize_incident(r) for r in rows]


def get_incident(incident_id: str) -> dict[str, Any] | None:
    """Return a single incident with its audit trail."""
    with closing(_connect()) as db:
        row = db.execute(
            "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
        ).fetchone()
        if row is None:
            return None
        events = db.execute(
            "SELECT * FROM incident_events WHERE incident_id = ? ORDER BY id",
            (incident_id,),
        ).fetchall()
    incident = _serialize_incident(row)
    incident["audit_trail"] = [_serialize_event(e) for e in events]
    return incident


def _log_event(
    db: sqlite3.Connection,
    incident_id: str,
    event_type: str,
    recorded_at: str,
    actor: str | None = None,
    detail: str = "",
) -> None:
    db.execute(
        "INSERT INTO incident_events (incident_id, event_type, recorded_at, actor, detail) "
        "VALUES (?, ?, ?, ?, ?)",
        (incident_id, event_type, recorded_at, actor, detail),
    )


def _serialize_incident(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "incident_id": row["incident_id"],
        "warning_event_id": row["warning_event_id"],
        "junction_id": row["junction_id"],
        "camera_id": row["camera_id"],
        "risk_level": row["risk_level"],
        "state": row["state"],
        "classification": row["classification"],
        "owner": row["owner"],
        "outcome": row["outcome"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "ack_status": row["ack_status"],
        "snapshot": json.loads(row["snapshot"]) if row["snapshot"] else None,
    }


def _serialize_event(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "incident_id": row["incident_id"],
        "event_type": row["event_type"],
        "recorded_at": row["recorded_at"],
        "actor": row["actor"],
        "detail": row["detail"],
    }
