import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

app = FastAPI(title="MOTO360 API")
DB_PATH = Path(os.environ.get("MOTO360_DB", "moto360.sqlite3"))


def connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE, event_type TEXT NOT NULL, recorded_at TEXT NOT NULL, payload TEXT NOT NULL)")
    return db


class EventInput(BaseModel):
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any]


def serialize(row):
    return {**dict(row), "payload": json.loads(row["payload"])}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201)
def append_event(event: EventInput):
    event_id = str(uuid4())
    recorded_at = datetime.now(timezone.utc).isoformat()
    with closing(connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO events (event_id, event_type, recorded_at, payload) VALUES (?, ?, ?, ?)",
            (event_id, event.event_type, recorded_at, json.dumps(event.payload, allow_nan=False)),
        )
        row = db.execute("SELECT * FROM events WHERE sequence = ?", (cursor.lastrowid,)).fetchone()
    return serialize(row)


@app.get("/events")
def query_events(after: int = Query(default=0, ge=0), limit: int = Query(default=100, ge=1, le=500)):
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM events WHERE sequence > ? ORDER BY sequence LIMIT ?", (after, limit)).fetchall()
    return [serialize(row) for row in rows]


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    await websocket.send_json({"type": "status", "state": "unavailable", "reasons": ["Live intelligence is not implemented"]})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
