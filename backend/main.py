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

from calibration import (
    CalibrationPoint,
    CalibrationResult,
    JunctionConfig,
    Zone,
    compute_calibration,
    list_junctions,
    load_junction,
    save_junction,
    t_junction_preset,
    zone_to_metres,
)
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


# Vision session management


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


# Junction Studio (calibration and lane zones)


class CalibPointInput(BaseModel):
    pixel_u: float = Field(ge=0)
    pixel_v: float = Field(ge=0)
    metre_x: float
    metre_y: float


class CalibrateInput(BaseModel):
    points: list[CalibPointInput] = Field(min_length=4)


class ZoneInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    polygon_px: list[list[float]] = Field(min_length=3)


class JunctionConfigInput(BaseModel):
    junction_id: str = Field(min_length=1, max_length=50)
    camera_id: str = Field(min_length=1, max_length=50)
    traffic_rule: str = Field(default="left-hand")
    calibration: CalibrateInput | None = None
    lanes: list[ZoneInput] = Field(default_factory=list)
    approach_paths: list[ZoneInput] = Field(default_factory=list)
    turning_zone: ZoneInput | None = None
    conflict_zone: ZoneInput | None = None


@app.post("/junction/calibrate")
def junction_calibrate(req: CalibrateInput):
    points = [CalibrationPoint(pixel=(p.pixel_u, p.pixel_v), metres=(p.metre_x, p.metre_y)) for p in req.points]
    result = compute_calibration(points)
    return result.to_dict()


@app.get("/junction/preset")
def junction_preset(junction_id: str = "MY-001", camera_id: str = "CAM 01"):
    return t_junction_preset(junction_id, camera_id)


@app.post("/junction/save")
def junction_save(req: JunctionConfigInput):
    calib: CalibrationResult | None = None
    if req.calibration:
        pts = [CalibrationPoint(pixel=(p.pixel_u, p.pixel_v), metres=(p.metre_x, p.metre_y)) for p in req.calibration.points]
        calib = compute_calibration(pts)
    zones = [
        Zone(name=z.name, polygon_px=[tuple(c) for c in z.polygon_px])
        for z in req.lanes
    ]
    paths = [
        Zone(name=z.name, polygon_px=[tuple(c) for c in z.polygon_px])
        for z in req.approach_paths
    ]
    turning = Zone(name=req.turning_zone.name, polygon_px=[tuple(c) for c in req.turning_zone.polygon_px]) if req.turning_zone else None
    conflict = Zone(name=req.conflict_zone.name, polygon_px=[tuple(c) for c in req.conflict_zone.polygon_px]) if req.conflict_zone else None
    if calib:
        for z in zones + paths:
            zone_to_metres(z, calib)
        if turning:
            zone_to_metres(turning, calib)
        if conflict:
            zone_to_metres(conflict, calib)
    config = JunctionConfig(
        junction_id=req.junction_id,
        camera_id=req.camera_id,
        calibration=calib,
        lanes=zones,
        approach_paths=paths,
        turning_zone=turning,
        conflict_zone=conflict,
        traffic_rule=req.traffic_rule,
    )
    save_junction(config)
    return config.to_dict()


@app.get("/junction/{junction_id}/{camera_id}")
def junction_load(junction_id: str, camera_id: str):
    config = load_junction(junction_id, camera_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Junction config not found")
    return config


@app.get("/junctions")
def junction_list():
    return list_junctions()
