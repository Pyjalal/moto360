"""M07 5G Control Centre: delivery and latency measurement.

Measures warning delivery latency for two modes:
    local  – same-machine or LAN delivery (no external internet needed)
    relay  – external backend reachable over a verified cellular connection

For each warning delivery, logs a timing record:
    trigger_at      – when the warning was created
    delivery_at     – when it reached the display
    render_ack_at   – when the display confirmed render
    expires_at      – when the warning expired
    rtt_ms          – round-trip time (trigger → render ACK)
    failed          – true if delivery or ACK failed
    mode            – "local" or "relay"

Clock sync approach:
    Local mode uses a single clock (same machine), so timestamps are
    directly comparable and one-way latency is exact. Relay mode requires
    NTP-synced clocks on both endpoints; one-way latency = delivery_at -
    trigger_at only if clocks are synchronised. RTT is always reliable
    (same clock for trigger and ACK on the server).

Product rules:
    - Late and expired alerts are reported, not hidden.
    - Same-hotspot LAN is not cellular proof — mode is recorded with
      every measurement.
    - Connectivity view shows live latency, delivery success and offline.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

DB_PATH = Path(os.environ.get("MOTO360_DB", "moto360.sqlite3"))


def _connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS measurements ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "event_id TEXT NOT NULL, "
        "mode TEXT NOT NULL, "
        "trigger_at TEXT NOT NULL, "
        "delivery_at TEXT, "
        "render_ack_at TEXT, "
        "expires_at TEXT, "
        "rtt_ms REAL, "
        "failed INTEGER NOT NULL DEFAULT 0, "
        "failure_reason TEXT)"
    )
    return db


def record_measurement(
    event_id: str,
    mode: str,
    trigger_at: str,
    delivery_at: str | None = None,
    render_ack_at: str | None = None,
    expires_at: str | None = None,
    rtt_ms: float | None = None,
    failed: bool = False,
    failure_reason: str | None = None,
) -> dict[str, Any]:
    """Record a single delivery timing measurement."""
    if mode not in ("local", "relay"):
        raise ValueError("mode must be 'local' or 'relay'")
    with closing(_connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO measurements "
            "(event_id, mode, trigger_at, delivery_at, render_ack_at, expires_at, "
            "rtt_ms, failed, failure_reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_id, mode, trigger_at, delivery_at, render_ack_at,
                expires_at, rtt_ms, int(failed), failure_reason,
            ),
        )
        row = db.execute(
            "SELECT * FROM measurements WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return _serialize(row)


def list_measurements(limit: int = 100) -> list[dict[str, Any]]:
    """Return recent measurements, newest first."""
    with closing(_connect()) as db:
        rows = db.execute(
            "SELECT * FROM measurements ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_serialize(r) for r in rows]


def get_connectivity_status() -> dict[str, Any]:
    """Compute aggregate connectivity metrics from recent measurements."""
    with closing(_connect()) as db:
        rows = db.execute(
            "SELECT * FROM measurements ORDER BY id DESC LIMIT 50"
        ).fetchall()

    if not rows:
        return {
            "mode": "local",
            "online": False,
            "recent_count": 0,
            "delivery_success_rate": 0.0,
            "avg_rtt_ms": None,
            "last_rtt_ms": None,
            "expired_count": 0,
            "failed_count": 0,
            "clock_sync": "single-clock (local mode)",
        }

    total = len(rows)
    successful = [r for r in rows if not r["failed"]]
    failed = [r for r in rows if r["failed"]]
    rtts = [r["rtt_ms"] for r in successful if r["rtt_ms"] is not None]

    # Check for expired warnings that were still delivered.
    # "Late" means the warning reached the display after its own expiry, not
    # that it has expired since (every old warning has).
    def _late(r: Any) -> bool:
        try:
            return datetime.fromisoformat(r["delivery_at"]) > datetime.fromisoformat(r["expires_at"])
        except (TypeError, ValueError):
            return False

    expired_delivered = [r for r in rows if _late(r)]

    last_mode = rows[0]["mode"] if rows else "local"

    return {
        "mode": last_mode,
        "online": len(successful) > 0,
        "recent_count": total,
        "delivery_success_rate": round(len(successful) / total, 2) if total else 0.0,
        "avg_rtt_ms": round(sum(rtts) / len(rtts), 1) if rtts else None,
        "last_rtt_ms": round(rtts[0], 1) if rtts else None,
        "expired_count": len(expired_delivered),
        "failed_count": len(failed),
        "clock_sync": "single-clock (local mode)" if last_mode == "local" else "NTP-synced (relay mode)",
    }


def measure_delivery(
    event_id: str,
    trigger_at: str,
    delivery_at: str,
    expires_at: str | None = None,
    render_ack_at: str | None = None,
    mode: str = "local",
) -> dict[str, Any]:
    """Convenience: compute RTT and record a measurement."""
    try:
        t_trigger = datetime.fromisoformat(trigger_at).timestamp()
        t_ack = datetime.fromisoformat(render_ack_at).timestamp() if render_ack_at else None
        rtt_ms = (t_ack - t_trigger) * 1000 if t_ack else None
    except (ValueError, OSError):
        rtt_ms = None

    failed = render_ack_at is None
    failure_reason = "No render ACK received" if failed else None

    # Check if the warning was expired when delivered.
    if expires_at and delivery_at:
        try:
            t_expiry = datetime.fromisoformat(expires_at).timestamp()
            t_delivery = datetime.fromisoformat(delivery_at).timestamp()
            if t_delivery > t_expiry:
                failure_reason = "Delivered after expiry"
        except (ValueError, OSError):
            pass

    return record_measurement(
        event_id=event_id,
        mode=mode,
        trigger_at=trigger_at,
        delivery_at=delivery_at,
        render_ack_at=render_ack_at,
        expires_at=expires_at,
        rtt_ms=rtt_ms,
        failed=failed,
        failure_reason=failure_reason,
    )


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "event_id": row["event_id"],
        "mode": row["mode"],
        "trigger_at": row["trigger_at"],
        "delivery_at": row["delivery_at"],
        "render_ack_at": row["render_ack_at"],
        "expires_at": row["expires_at"],
        "rtt_ms": row["rtt_ms"],
        "failed": bool(row["failed"]),
        "failure_reason": row["failure_reason"],
    }
