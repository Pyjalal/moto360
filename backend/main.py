import json
import os
import sqlite3
import threading
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import cv2
from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, Field

from vision import VisionPipeline, draw_tracks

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
    recorded_at = datetime.now(UTC).isoformat()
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


# ---------------------------------------------------------------------------
# Vision session management
# ---------------------------------------------------------------------------


class VisionSession:
    """Manages a background vision pipeline reading from a video source.

    The session runs the pipeline in a daemon thread, processing frames as
    fast as the source provides them.  The latest annotated JPEG and status
    snapshot are kept in memory for MJPEG streaming and WebSocket consumers.
    """

    def __init__(self) -> None:
        self.pipeline: VisionPipeline | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._latest_status: dict[str, Any] = {
            "state": "unavailable",
            "reasons": ["No video source configured"],
            "fps": 0.0,
            "processing_latency_ms": 0.0,
            "frame_fresh": False,
            "active_tracks": 0,
            "lost_tracks": 0,
        }
        self._latest_observations: list[dict[str, Any]] = []
        self.source: str | None = None
        self.camera_id: str = "cam-001"

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, source: str, camera_id: str = "cam-001") -> None:
        if self.is_running:
            raise RuntimeError("Vision session is already running; stop it first")
        self.pipeline = VisionPipeline(camera_id=camera_id)
        self.source = source
        self.camera_id = camera_id
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
        self.pipeline = None
        self.source = None
        with self._lock:
            self._latest_jpeg = None
            self._latest_status = {
                "state": "unavailable",
                "reasons": ["Vision session stopped"],
                "fps": 0.0,
                "processing_latency_ms": 0.0,
                "frame_fresh": False,
                "active_tracks": 0,
                "lost_tracks": 0,
            }
            self._latest_observations = []

    def _run(self) -> None:
        cap = VisionPipeline.open_source(self.source)
        try:
            for _, frame in VisionPipeline.iter_frames(cap):
                if self._stop.is_set():
                    break
                capture_epoch = time.time()
                observations, status = self.pipeline.process_frame(frame, capture_epoch)
                annotated = draw_tracks(frame.copy(), observations)
                ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 70])
                with self._lock:
                    if ok:
                        self._latest_jpeg = buf.tobytes()
                    self._latest_status = status.to_dict()
                    self._latest_observations = [obs.to_dict() for obs in observations]
                # For RTSP (infinite stream), pace to ~30 FPS max.
                time.sleep(1.0 / 30)
        except (ValueError, OSError, RuntimeError):
            with self._lock:
                self._latest_status = {
                    "state": "unavailable",
                    "reasons": ["Vision pipeline error"],
                    "fps": 0.0,
                    "processing_latency_ms": 0.0,
                    "frame_fresh": False,
                    "active_tracks": 0,
                    "lost_tracks": 0,
                }
        finally:
            cap.release()

    def status(self) -> dict[str, Any]:
        with self._lock:
            result = dict(self._latest_status)
        result["source"] = self.source
        result["camera_id"] = self.camera_id
        result["running"] = self.is_running
        return result

    def tracks(self) -> list[dict[str, Any]]:
        if self.pipeline is None:
            return []
        return self.pipeline.get_tracks()

    def latest_observations(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._latest_observations)

    def latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._latest_jpeg


session = VisionSession()


class VisionStartInput(BaseModel):
    source: str = Field(min_length=1, description="MP4 file path or RTSP URL")
    camera_id: str = Field(default="cam-001", min_length=1)


@app.post("/vision/start")
def vision_start(req: VisionStartInput):
    try:
        session.start(req.source, req.camera_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"source": req.source, "camera_id": req.camera_id, "running": True}


@app.post("/vision/stop")
def vision_stop():
    session.stop()
    return {"running": False}


@app.get("/vision/status")
def vision_status():
    return session.status()


@app.get("/vision/tracks")
def vision_tracks():
    return session.tracks()


@app.get("/vision/stream")
def vision_stream():
    """MJPEG stream of the live annotated video feed."""
    jpeg = session.latest_jpeg()
    if jpeg is None:
        return Response(status_code=503, content="No video stream available")
    return Response(content=jpeg, media_type="image/jpeg")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            status = session.status()
            observations = session.latest_observations()
            await websocket.send_json({
                "type": "vision",
                "status": status,
                "observations": observations,
            })
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
