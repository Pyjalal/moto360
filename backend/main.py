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
import numpy as np
from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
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
from connectivity import (
    get_connectivity_status,
    list_measurements,
    measure_delivery,
)
from demo import CAMERA_ID as DEMO_CAMERA_ID
from demo import DemoRunner
from incident import (
    CLASSIFICATIONS as INCIDENT_CLASSIFICATIONS,
)
from incident import (
    assign_owner,
    classify_incident,
    close_incident,
    create_incident,
    get_incident,
    list_incidents,
    record_action,
)
from intervention import InterventionInput, compare_intervention
from prediction import Predictor, TrackSnapshot, TransparentPredictor
from readiness import ReadinessInput, assess_camera
from scenario_lab import (
    Scene,
    SceneRecordInput,
    SceneSelection,
    evaluate_scene,
    recorded_scene,
    simulated_scene,
)
from simulation import list_scenarios, run_scenario
from validation.performance import FIXTURE as PERFORMANCE_FIXTURE
from validation.performance import evaluate_holdout, summarize_recorded_transport
from vision import YOLO, VisionPipeline, draw_tracks
from warning import (
    acknowledge,
    current_warning,
    deliver_warning,
    get_warning,
    list_acks,
)

app = FastAPI(title="MOTO360 API")
# The Vite dev server (port 5173) calls this API from another origin. Without CORS
# headers the browser blocks every request and the UI shows SYSTEM UNAVAILABLE.
# Loopback and private-LAN origins only (the iPad on the same hotspot); there is still no authentication.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
    allow_methods=["*"],
    allow_headers=["*"],
)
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


WEB_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@app.get("/runtime")
def runtime_status(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {
        "api_contract": 1,
        "revision": os.environ.get("MOTO360_REVISION"),
        "modules": {
            "safety_lab": {"available": True},
            "insights": {"available": PERFORMANCE_FIXTURE.is_file()},
            "camera": {"available": YOLO is not None, "configured_junctions": len(list_junctions()),
                       "local_mp4s": len(list(PERFORMANCE_FIXTURE.parent.glob("*.mp4")))},
        },
    }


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
        self._capture_epoch: float | None = None
        self._frame_size: tuple[int, int] | None = None
        self._started_at: str | None = None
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
        with self._lock:
            self._capture_epoch = None
            self._frame_size = None
            self._latest_jpeg = None
            self._latest_observations = []
            self._started_at = datetime.now(UTC).isoformat()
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
            self._capture_epoch = None
            self._frame_size = None
            self._started_at = None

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
                    self._capture_epoch = capture_epoch
                    self._frame_size = (frame.shape[1], frame.shape[0])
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
            capture_epoch = self._capture_epoch
            result["started_at"] = self._started_at
        running = self.is_running
        pipeline = self.pipeline
        if not running or pipeline is None:
            result["state"] = "unavailable"
            result["frame_fresh"] = False
            if result["reasons"] == ["Monitoring"]:
                result["reasons"] = ["Vision session is not running"]
        elif capture_epoch is None or time.time() - capture_epoch > pipeline.stale_threshold:
            result["state"] = "unavailable"
            result["frame_fresh"] = False
            result["reasons"] = ["No fresh camera frame"]
        result["source"] = self.source
        result["camera_id"] = self.camera_id
        result["running"] = running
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

    def readiness_evidence(self, camera_id: str) -> dict[str, Any]:
        with self._lock:
            if camera_id != self.camera_id or self._capture_epoch is None:
                return {}
            age = max(0, time.time() - self._capture_epoch)
            pipeline = self.pipeline
            fresh = (
                self.is_running and pipeline is not None and age <= pipeline.stale_threshold
                and self._latest_status["frame_fresh"]
            )
            return {
                **self._latest_status,
                "frame_fresh": fresh,
                "frame_age_ms": round(age * 1000),
                "frame_size": self._frame_size,
            }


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
            prediction = _current_prediction()
            warning = current_warning()
            await websocket.send_json({
                "type": "vision",
                "status": status,
                "observations": observations,
                "prediction": prediction,
                "warning": warning,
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


@app.post("/junction/readiness")
def junction_readiness(req: ReadinessInput):
    config = load_junction(req.junction_id, req.camera_id)
    return assess_camera(req, config, session.readiness_evidence(req.camera_id))


# Prediction engine


predictor: Predictor = TransparentPredictor()
demo_runner = DemoRunner(predictor)


class PredictionInput(BaseModel):
    junction_id: str = Field(min_length=1)
    camera_id: str = Field(min_length=1)


def _observations_to_snapshots(
    observations: list[dict[str, Any]],
    calibration: CalibrationResult | None,
) -> list[TrackSnapshot]:
    """Convert raw pixel observations to metre-space track snapshots."""
    if calibration is None:
        return []
    # Group observations by track_id, take the latest two for velocity.
    by_track: dict[int, list[dict[str, Any]]] = {}
    for obs in observations:
        tid = obs.get("track_id")
        if tid is None:
            continue
        by_track.setdefault(tid, []).append(obs)
    snapshots: list[TrackSnapshot] = []
    for tid, obs_list in by_track.items():
        obs_list.sort(key=lambda o: o.get("observed_at", ""))
        latest = obs_list[-1]
        bbox = latest.get("bbox_px", [0, 0, 0, 0])
        if len(bbox) < 4:
            continue
        center_px = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        pos_metres = calibration.pixel_to_metres(center_px[0], center_px[1])
        # Velocity from a least-squares fit over the recent observations of this
        # track (two-point differences amplify detection jitter into false forecasts).
        vx, vy = 0.0, 0.0
        samples: list[tuple[float, float, float]] = []
        for obs in obs_list[-8:]:
            box = obs.get("bbox_px", [0, 0, 0, 0])
            if len(box) < 4:
                continue
            try:
                ts = datetime.fromisoformat(obs.get("observed_at", "")).timestamp()
            except (ValueError, OSError):
                continue
            mx, my = calibration.pixel_to_metres((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            samples.append((ts, mx, my))
        if len(samples) >= 2:
            t_mean = sum(s[0] for s in samples) / len(samples)
            den = sum((s[0] - t_mean) ** 2 for s in samples)
            if den > 0:
                x_mean = sum(s[1] for s in samples) / len(samples)
                y_mean = sum(s[2] for s in samples) / len(samples)
                vx = sum((s[0] - t_mean) * (s[1] - x_mean) for s in samples) / den
                vy = sum((s[0] - t_mean) * (s[2] - y_mean) for s in samples) / den
        try:
            observed_epoch = datetime.fromisoformat(latest.get("observed_at", "")).timestamp()
        except (ValueError, OSError):
            observed_epoch = time.time()
        snapshots.append(
            TrackSnapshot(
                track_id=tid,
                cls=latest.get("class", "vehicle"),
                position_metres=pos_metres,
                velocity_metres_s=(vx, vy),
                observed_at=observed_epoch,
                confidence=float(latest.get("confidence", 0.0)),
            )
        )
    return snapshots


def _current_prediction() -> dict[str, Any]:
    """Compute the current prediction decision from the live session."""
    if demo_runner.running:
        # A synthetic scenario is driving the same predictor; it delivers its own warnings.
        return demo_runner.decision()
    status = session.status()
    if status["state"] == "unavailable":
        return {"state": "unavailable", "reasons": status["reasons"], "inputs": {}}
    junctions = list_junctions()
    j = next((item for item in junctions if item["camera_id"] == status["camera_id"]), None)
    if j is None:
        return {"state": "unavailable", "reasons": ["No junction configured for the active camera"], "inputs": {}}
    junction = load_junction(j["junction_id"], j["camera_id"])
    if junction is None or junction.get("calibration") is None:
        return {"state": "unavailable", "reasons": ["Junction not calibrated"], "inputs": {}}
    calib_data = junction["calibration"]
    calib = CalibrationResult(
        homography=np.array(calib_data["homography"]).reshape(3, 3),
        reprojection_error=calib_data["reprojection_error"],
    )
    observations = session.latest_observations()
    tracks = _observations_to_snapshots(observations, calib)
    decision = predictor.predict(tracks, junction, status.get("frame_fresh", False))
    result = decision.to_dict()
    # Product rule 4: immediate caution never waits for operator action.
    # Auto-deliver a warning when the decision is caution or conflict.
    if result["state"] in ("caution", "conflict"):
        try:
            deliver_warning(
                junction_id=j["junction_id"],
                camera_id=j["camera_id"],
                state=result["state"],
                reasons=result["reasons"],
            )
        except (ValueError, OSError):
            pass
    return result


@app.post("/prediction/evaluate")
def prediction_evaluate(req: PredictionInput):
    junction = load_junction(req.junction_id, req.camera_id)
    if junction is None:
        raise HTTPException(status_code=404, detail="Junction config not found")
    if junction.get("calibration") is None:
        raise HTTPException(status_code=400, detail="Junction has no calibration")
    calib_data = junction["calibration"]
    calib = CalibrationResult(
        homography=np.array(calib_data["homography"]).reshape(3, 3),
        reprojection_error=calib_data["reprojection_error"],
    )
    observations = session.latest_observations()
    tracks = _observations_to_snapshots(observations, calib)
    status = session.status()
    decision = predictor.predict(tracks, junction, status.get("frame_fresh", False))
    return decision.to_dict()


@app.get("/prediction/status")
def prediction_status():
    return _current_prediction()


# Warning delivery (M08 Smart Roadside Display)


class WarningDeliverInput(BaseModel):
    junction_id: str = Field(min_length=1, max_length=50)
    camera_id: str = Field(min_length=1, max_length=50)
    state: str = Field(description="'caution' or 'conflict'")
    reasons: list[str] = Field(min_length=1)
    ttl_seconds: float = Field(default=10.0, gt=0, le=300)


class WarningAckInput(BaseModel):
    event_id: str = Field(min_length=1)
    rendered_at: str = Field(min_length=1)


@app.post("/warning/deliver", status_code=201)
def warning_deliver(req: WarningDeliverInput):
    if req.state not in ("caution", "conflict"):
        raise HTTPException(status_code=422, detail="state must be 'caution' or 'conflict'")
    try:
        warning = deliver_warning(
            junction_id=req.junction_id,
            camera_id=req.camera_id,
            state=req.state,
            reasons=req.reasons,
            ttl_seconds=req.ttl_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return warning


@app.get("/warning/current")
def warning_current():
    """Return the latest non-expired warning, or null (blank display)."""
    return current_warning()


@app.get("/warning/display-state")
def warning_display_state(response: Response):
    """Resolve the roadside display state without changing operational records."""
    response.headers["Cache-Control"] = "no-store"
    if demo_runner.running:
        # The live demo runner is the source: show its current warning, or blank.
        warning = current_warning(DEMO_CAMERA_ID)
        return {"state": "warning", "warning": warning} if warning is not None else {"state": "blank", "warning": None}
    status = session.status()
    if not status["running"] or not status["frame_fresh"] or status["state"] == "unavailable":
        return {"state": "unavailable", "warning": None}
    warning = current_warning(status["camera_id"])
    started_at = status.get("started_at")
    if warning is not None and (started_at is None or warning["created_at"] >= started_at):
        return {"state": "warning", "warning": warning}
    return {"state": "blank", "warning": None}


@app.post("/warning/ack", status_code=201)
def warning_ack(req: WarningAckInput):
    ack = acknowledge(req.event_id, req.rendered_at)
    # Log the delivery on one clock (the server's): warning created -> render ACK received.
    # Over a LAN or cellular link this includes the return trip, so it is an upper bound.
    warning = get_warning(req.event_id)
    if warning is not None:
        try:
            measure_delivery(
                event_id=req.event_id,
                trigger_at=warning["created_at"],
                delivery_at=ack["acknowledged_at"],
                expires_at=warning["expires_at"],
                render_ack_at=ack["acknowledged_at"],
                mode=os.environ.get("MOTO360_LINK_MODE", "local"),
            )
        except (ValueError, OSError):
            pass
    return ack


@app.get("/warning/acks")
def warning_acks(event_id: str | None = Query(default=None)):
    return list_acks(event_id)


# Incident management (M01 Operator workflow)


class IncidentCreateInput(BaseModel):
    junction_id: str = Field(min_length=1, max_length=50)
    camera_id: str = Field(min_length=1, max_length=50)
    risk_level: str = Field(description="'caution' or 'conflict'")
    warning_event_id: str | None = None
    ack_status: str = Field(default="pending")
    snapshot: dict[str, Any] | None = None


class ClassifyInput(BaseModel):
    classification: str = Field(description="actual-incident, near-miss, false-alert, uncertain")
    actor: str | None = None


class AssignInput(BaseModel):
    owner: str = Field(min_length=1, max_length=100)
    actor: str | None = None


class ActionInput(BaseModel):
    action: str = Field(min_length=1, max_length=500)
    actor: str | None = None


class CloseInput(BaseModel):
    outcome: str = Field(min_length=1, max_length=500)
    actor: str | None = None


@app.post("/incidents", status_code=201)
def incident_create(req: IncidentCreateInput):
    if req.risk_level not in ("caution", "conflict"):
        raise HTTPException(status_code=422, detail="risk_level must be 'caution' or 'conflict'")
    try:
        incident = create_incident(
            junction_id=req.junction_id,
            camera_id=req.camera_id,
            risk_level=req.risk_level,
            warning_event_id=req.warning_event_id,
            ack_status=req.ack_status,
            snapshot=req.snapshot,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return incident


@app.get("/incidents")
def incident_list(state: str | None = Query(default=None)):
    return list_incidents(state)


@app.get("/incidents/{incident_id}")
def incident_detail(incident_id: str):
    incident = get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@app.post("/incidents/{incident_id}/classify")
def incident_classify(incident_id: str, req: ClassifyInput):
    if req.classification not in INCIDENT_CLASSIFICATIONS:
        raise HTTPException(status_code=422, detail=f"classification must be one of {INCIDENT_CLASSIFICATIONS}")
    try:
        return classify_incident(incident_id, req.classification, req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/incidents/{incident_id}/assign")
def incident_assign(incident_id: str, req: AssignInput):
    try:
        return assign_owner(incident_id, req.owner, req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/incidents/{incident_id}/action")
def incident_action(incident_id: str, req: ActionInput):
    try:
        return record_action(incident_id, req.action, req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/incidents/{incident_id}/close")
def incident_close(incident_id: str, req: CloseInput):
    try:
        return close_incident(incident_id, req.outcome, req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# Simulation (V01-V03 footage and ground truth)


class SimulationRunInput(BaseModel):
    scenario_id: str = Field(min_length=1, description="V01, V02, or V03")


@app.get("/simulation/scenarios")
def sim_scenarios():
    return list_scenarios()


@app.post("/simulation/run")
def sim_run(req: SimulationRunInput):
    try:
        result = run_scenario(req.scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result.to_dict()


@app.get("/scenario-lab/events")
def scene_events(before: int | None = Query(default=None, ge=1)):
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT event_id, event_type, sequence, recorded_at FROM events "
            "WHERE (? IS NULL OR sequence < ?) ORDER BY sequence DESC LIMIT 50",
            (before, before),
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/scenario-lab/record", status_code=201)
def scene_record(req: SceneRecordInput):
    try:
        if req.scenario_id and not (req.junction_id or req.camera_id):
            scene = simulated_scene(req.scenario_id)
        elif req.junction_id and req.camera_id and not req.scenario_id:
            config = load_junction(req.junction_id, req.camera_id)
            if not config or not config.get("calibration"):
                raise ValueError("Save a calibrated junction for this camera first.")
            status = session.status()
            if not status["running"] or status["camera_id"] != req.camera_id:
                raise ValueError("Start the vision session for this camera first.")
            data = config["calibration"]
            calibration = CalibrationResult(np.array(data["homography"]).reshape(3, 3), data["reprojection_error"])
            histories = session.tracks()
            if not histories:
                raise ValueError("No tracks have been recorded by this camera.")
            scene = recorded_scene(
                config, histories, lambda obs: _observations_to_snapshots(obs, calibration),
                status["frame_fresh"] and status["state"] != "unavailable",
            )
        else:
            raise ValueError("Select one simulation or one saved camera.")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return append_event(EventInput(event_type="scenario_recording", payload={"scene": scene.model_dump(mode="json")}))


def _resolve_scene(scenario_id: str | None, event_id: str | None) -> Scene:
    if bool(scenario_id) == bool(event_id):
        raise HTTPException(status_code=422, detail="Select one simulation or stored event.")
    if scenario_id:
        return simulated_scene(scenario_id)
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Stored event not found.")
    payload = serialize(row)["payload"]
    if "scene" not in payload:
        raise ValueError("This event has no replayable calibrated track evidence.")
    return Scene.model_validate(payload["scene"])


@app.post("/scenario-lab/evaluate")
def scene_evaluate(req: SceneSelection):
    try:
        return evaluate_scene(_resolve_scene(req.scenario_id, req.event_id), req, TransparentPredictor())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/intervention-lab/compare")
def intervention_compare(req: InterventionInput):
    try:
        return compare_intervention(_resolve_scene(req.scenario_id, req.event_id), req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/performance-lab/report")
def performance_report(response: Response, include_evidence: bool = False):
    if not PERFORMANCE_FIXTURE.is_file():
        raise HTTPException(status_code=503, detail="The frozen performance holdout is missing. Restore data/performance-heldout-v1.csv from the repository.")
    try:
        controlled = evaluate_holdout()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="The performance holdout could not be loaded or validated.") from exc
    if not include_evidence:
        controlled = {
            **{key: value for key, value in controlled.items() if key != "cases"},
            "cases": [{key: value for key, value in case.items() if key != "frames"} for case in controlled["cases"]],
        }
    transport = summarize_recorded_transport(list_measurements(limit=100))
    if not include_evidence:
        transport = {"modes": transport["modes"]}
    else:
        response.headers["Content-Disposition"] = 'attachment; filename="moto360-performance-evidence.json"'
    return {"controlled": controlled, "recorded_transport": transport}


# Live demo runner: synthetic encounters through the real warning path


class DemoStartInput(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=10)
    moto_kmh: float | None = Field(default=None, ge=20, le=110)
    gap_s: float = Field(default=0.0, ge=-1.5, le=1.5)
    loop: bool = True


@app.get("/demo/state")
def demo_state():
    return demo_runner.state()


@app.post("/demo/start")
def demo_start(req: DemoStartInput):
    try:
        return demo_runner.start(req.scenario_id, req.moto_kmh, req.gap_s, req.loop)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/demo/stop")
def demo_stop():
    return demo_runner.stop()


# Connectivity and latency measurement (M07 5G Control Centre)


class MeasureDeliveryInput(BaseModel):
    event_id: str = Field(min_length=1)
    trigger_at: str = Field(min_length=1)
    delivery_at: str = Field(min_length=1)
    expires_at: str | None = None
    render_ack_at: str | None = None
    mode: str = Field(default="local", description="'local' or 'relay'")


@app.get("/connectivity/status")
def connectivity_status():
    return get_connectivity_status()


@app.get("/connectivity/measurements")
def connectivity_measurements(limit: int = Query(default=100, ge=1, le=500)):
    return list_measurements(limit)


@app.post("/connectivity/measure", status_code=201)
def connectivity_measure(req: MeasureDeliveryInput):
    if req.mode not in ("local", "relay"):
        raise HTTPException(status_code=422, detail="mode must be 'local' or 'relay'")
    try:
        result = measure_delivery(
            event_id=req.event_id,
            trigger_at=req.trigger_at,
            delivery_at=req.delivery_at,
            expires_at=req.expires_at,
            render_ack_at=req.render_ack_at,
            mode=req.mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


# Phone companion app (helmet relay), served from the same origin as the API.
_companion = Path(__file__).resolve().parent.parent / "companion"
if _companion.is_dir():
    app.mount("/companion", StaticFiles(directory=_companion, html=True), name="companion")


if (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="frontend-assets")


@app.get("/", include_in_schema=False)
@app.get("/sites", include_in_schema=False)
@app.get("/safety-lab", include_in_schema=False)
@app.get("/insights", include_in_schema=False)
@app.get("/connectivity", include_in_schema=False)
@app.get("/roadside-display", include_in_schema=False)
@app.get("/operator-workflow", include_in_schema=False)
@app.get("/live-demo", include_in_schema=False)
def frontend():
    index = WEB_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(status_code=503, detail="Build the frontend first with npm --prefix frontend run build.")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
