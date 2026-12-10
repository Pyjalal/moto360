"""M01 Vision pipeline: video ingest, YOLO detection, ByteTrack tracking.

Turns an MP4 file or RTSP stream into timestamped tracks of road users.
Emits observations in the shared track schema and reports frame freshness
and track loss so downstream consumers can go ``unavailable``.

Shared track schema (docs/contracts/README.md):
    camera_id     – non-empty string
    observed_at   – UTC ISO 8601
    track_id      – identifier scoped to camera and tracking session
    class         – e.g. motorcycle or vehicle
    confidence    – 0–1
    bbox_px       – [left, top, right, bottom] pixel coordinates

Product rules honoured here:
    - Stale frames, lost tracks or open failure → state ``unavailable``.
    - The app produces its own detections; input video must be raw.
    - Pixel bounding boxes are not metres.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

import cv2

logger = logging.getLogger("moto360.vision")

# Ultralytics is an optional, heavyweight dependency.  Import lazily so the
# module can still be imported (and the rest of the API tested) on machines
# where torch/ultralytics are not installed.
try:
    from ultralytics import YOLO
except ImportError:  # pragma: no cover - exercised only without the package
    YOLO = None  # type: ignore[assignment,unused-ignore]

# COCO class ids we care about, mapped to the contract's class names.
COCO_CLASSES: dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# Seconds before a frame is considered stale (product rule: fail visible).
STALE_THRESHOLD = 2.0
# Default YOLO model weights.  yolov8n is the smallest and fastest.
DEFAULT_MODEL = "yolov8n.pt"
# How many recent observations to keep per track.
MAX_HISTORY = 300


@dataclass(frozen=True)
class Observation:
    """One detection belonging to a track, in the shared schema."""

    camera_id: str
    observed_at: str
    track_id: int
    cls: str
    confidence: float
    bbox_px: tuple[int, int, int, int]
    # Internal capture epoch (seconds) for liveness; not serialised.
    capture_epoch: float = 0.0
    media_s: float | None = None

    def to_dict(self) -> dict[str, Any]:
        left, top, right, bottom = self.bbox_px
        return {
            "camera_id": self.camera_id,
            "observed_at": self.observed_at,
            "track_id": self.track_id,
            "class": self.cls,
            "confidence": round(self.confidence, 4),
            "bbox_px": [left, top, right, bottom],
            "media_s": self.media_s,
        }


@dataclass
class TrackState:
    """Per-track history and liveness."""

    track_id: int
    cls: str
    observations: list[Observation] = field(default_factory=list)
    last_seen: float = 0.0

    def add(self, obs: Observation) -> None:
        self.observations.append(obs)
        self.last_seen = obs.capture_epoch
        if len(self.observations) > MAX_HISTORY:
            self.observations.pop(0)

    @property
    def is_lost(self) -> bool:
        """True when the track has not been seen recently."""
        return bool(self.last_seen) and (time.time() - self.last_seen > STALE_THRESHOLD)


@dataclass
class VisionStatus:
    """Snapshot of pipeline health for downstream consumers."""

    state: str  # monitor | unavailable
    reasons: list[str]
    fps: float
    processing_latency_ms: float
    frame_fresh: bool
    active_tracks: int
    lost_tracks: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "reasons": self.reasons,
            "fps": round(self.fps, 1),
            "processing_latency_ms": round(self.processing_latency_ms, 1),
            "frame_fresh": self.frame_fresh,
            "active_tracks": self.active_tracks,
            "lost_tracks": self.lost_tracks,
        }


class VisionPipeline:
    """Live vision pipeline wrapping YOLO + ByteTrack.

    The pipeline is driven by :meth:`process_frame`, which accepts a raw BGR
    frame (as read by OpenCV) and returns observations for that frame plus a
    status snapshot.  :meth:`open_source` and :meth:`iter_frames` handle
    ingest from MP4 files or RTSP URLs.
    """

    def __init__(
        self,
        camera_id: str = "cam-001",
        model: str = DEFAULT_MODEL,
        confidence: float = 0.25,
        stale_threshold: float = STALE_THRESHOLD,
    ) -> None:
        if YOLO is None:
            raise RuntimeError(
                "ultralytics is not installed; install backend requirements to use the vision pipeline"
            )
        self.camera_id = camera_id
        self.confidence = confidence
        self.stale_threshold = stale_threshold
        self._model = YOLO(model)
        self._tracks: dict[int, TrackState] = {}
        self._archive: list[dict[str, Any]] = []
        self._lifecycle: dict[int, str] = {}
        self._last_capture_epoch: float = 0.0
        self._frame_count = 0
        self._fps_accum: list[float] = []
        self._latency_accum: list[float] = []

    @staticmethod
    def open_source(source: str) -> cv2.VideoCapture:
        """Open an MP4 file path or RTSP URL via OpenCV.

        Raises ``ValueError`` if the source cannot be opened.
        """
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video source: {source}")
        return cap

    @staticmethod
    def iter_frames(cap: cv2.VideoCapture) -> Iterator[tuple[int, Any]]:
        """Yield ``(frame_index, frame)`` tuples until the source ends."""
        index = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield index, frame
            index += 1

    def process_frame(
        self, frame: Any, capture_epoch: float | None = None, *, media_s: float | None = None,
    ) -> tuple[list[Observation], VisionStatus]:
        """Run YOLO detection + ByteTrack on one BGR frame.

        Returns observations for this frame and a status snapshot.  Timing
        measurements (FPS, latency) are accumulated here so callers always
        get the latest measured values.
        """
        if capture_epoch is None:
            capture_epoch = time.time()
        self._last_capture_epoch = capture_epoch

        start = time.perf_counter()
        results = self._model.track(
            frame,
            tracker="bytetrack.yaml",
            persist=True,
            verbose=False,
            conf=self.confidence,
            classes=list(COCO_CLASSES),
        )
        latency = (time.perf_counter() - start) * 1000

        self._frame_count += 1
        self._latency_accum.append(latency)
        if len(self._latency_accum) > 60:
            self._latency_accum.pop(0)
        if latency > 0:
            self._fps_accum.append(1000.0 / latency)
            if len(self._fps_accum) > 60:
                self._fps_accum.pop(0)

        observations = self._extract_observations(results, capture_epoch)
        if media_s is not None:
            observations = [replace(obs, media_s=media_s) for obs in observations]
        now = time.time()
        self._update_tracks(observations, now)
        self._retire_tracks(observations, media_s if media_s is not None else capture_epoch, frame.shape[:2])
        return observations, self._status(now)

    def _extract_observations(self, results: Iterable[Any], capture_epoch: float) -> list[Observation]:
        """Convert YOLO tracking results into contract observations."""
        observations: list[Observation] = []
        for result in results:
            boxes = result.boxes
            if boxes is None or boxes.id is None:
                continue
            ids = boxes.id.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            clses = boxes.cls.cpu().numpy().astype(int)
            xyxy = boxes.xyxy.cpu().numpy().astype(int)
            observed_at = datetime.fromtimestamp(capture_epoch, tz=UTC).isoformat()
            for track_id, conf, cls_id, bbox in zip(ids, confs, clses, xyxy, strict=True):
                cls_name = COCO_CLASSES.get(int(cls_id))
                if cls_name is None:
                    continue
                left, top, right, bottom = [int(v) for v in bbox]
                observations.append(
                    Observation(
                        camera_id=self.camera_id,
                        observed_at=observed_at,
                        track_id=int(track_id),
                        cls=cls_name,
                        confidence=float(conf),
                        bbox_px=(left, top, right, bottom),
                        capture_epoch=capture_epoch,
                    )
                )
        return observations

    def _update_tracks(self, observations: list[Observation], now: float) -> None:
        for obs in observations:
            track = self._tracks.get(obs.track_id)
            if track is None:
                track = TrackState(track_id=obs.track_id, cls=obs.cls)
                self._tracks[obs.track_id] = track
            track.add(obs)

    @staticmethod
    def _outward(track: TrackState, width: int, height: int) -> bool:
        if len(track.observations) < 2:
            return False
        prev, last = [obs.bbox_px for obs in track.observations[-2:]]
        a, b, c, d = last
        dx = a + c - prev[0] - prev[2]
        dy = b + d - prev[1] - prev[3]
        return bool(
            (a < width * 0.035 and dx < -1) or (c > width * 0.965 and dx > 1)
            or (b < height * 0.035 and dy < -1) or (d > height * 0.965 and dy > 1)
        )

    def _retire_tracks(self, observations, clock, dimensions):
        current = {obs.track_id for obs in observations}
        h, w = dimensions
        self._lifecycle = {}
        for track_id, track in list(self._tracks.items()):
            last = track.observations[-1]
            age = clock - (last.media_s if last.media_s is not None else last.capture_epoch)
            if track_id in current:
                self._lifecycle[track_id] = "active"
            elif self._outward(track, w, h) or age >= 2.0:
                disposition = "exited" if self._outward(track, w, h) else "archived"
                self._archive.append(self._track_dict(track, disposition))
                del self._archive[:-64]
                del self._tracks[track_id]
            else:
                self._lifecycle[track_id] = "occluded" if age < 0.35 else "lost"
        # An overloaded tracker cannot claim safe visibility.
        self._overflow = len(self._tracks) > 256
        if self._overflow:
            for track_id in list(self._tracks)[:-256]:
                del self._tracks[track_id]
                self._lifecycle.pop(track_id, None)

    def _status(self, now: float) -> VisionStatus:
        """Build a status snapshot from current pipeline state."""
        frame_fresh = bool(self._last_capture_epoch) and (now - self._last_capture_epoch) <= self.stale_threshold
        active = sum(state == "active" for state in self._lifecycle.values())
        lost = sum(state in {"occluded", "lost"} for state in self._lifecycle.values())

        reasons: list[str] = []
        if not frame_fresh:
            reasons.append("Frame is stale")
        if lost > 0:
            reasons.append(f"{lost} track(s) temporarily occluded or unexpectedly lost")
        if getattr(self, "_overflow", False):
            reasons.append("Track capacity exceeded")
        if any(len(self._tracks[tid].observations) < 2 for tid, state in self._lifecycle.items() if state == "active"):
            reasons.append("Waiting for consecutive track observations")
        if self._frame_count == 0:
            reasons.append("No frames processed yet")

        state = "unavailable" if reasons else "monitor"
        fps = sum(self._fps_accum) / len(self._fps_accum) if self._fps_accum else 0.0
        latency = sum(self._latency_accum) / len(self._latency_accum) if self._latency_accum else 0.0
        return VisionStatus(
            state=state,
            reasons=reasons or ["Monitoring"],
            fps=fps,
            processing_latency_ms=latency,
            frame_fresh=frame_fresh,
            active_tracks=active,
            lost_tracks=lost,
        )

    def get_tracks(self) -> list[dict[str, Any]]:
        """Return all tracks with their observation history."""
        active = [self._track_dict(track, self._lifecycle.get(track.track_id, "active"))
                  for track in sorted(self._tracks.values(), key=lambda t: t.track_id)]
        return [*self._archive, *active]

    @staticmethod
    def _track_dict(track: TrackState, state: str) -> dict:
        return {
            "track_id": track.track_id, "class": track.cls, "status": state,
            "observations": [obs.to_dict() for obs in track.observations],
            "last_seen": datetime.fromtimestamp(track.last_seen, tz=UTC).isoformat(),
            "is_lost": state in {"occluded", "lost"},
        }

    def get_observations(self) -> list[dict[str, Any]]:
        """Return the latest observation per active track."""
        latest: list[dict[str, Any]] = []
        for track in sorted(self._tracks.values(), key=lambda t: t.track_id):
            if track.observations:
                latest.append(track.observations[-1].to_dict())
        return latest

    def reset(self) -> None:
        """Clear all tracks and counters (e.g. when switching sources)."""
        self._tracks.clear()
        self._archive.clear()
        self._lifecycle.clear()
        self._overflow = False
        for tracker in getattr(getattr(self._model, "predictor", None), "trackers", ()):
            tracker.reset()
        self._frame_count = 0
        self._fps_accum.clear()
        self._latency_accum.clear()
        self._last_capture_epoch = 0.0


def draw_tracks(frame: Any, observations: list[Observation]) -> Any:
    """Draw bounding boxes and track IDs on a frame for the live view.

    The annotations are produced by the app itself — the input video must
    be raw, with no baked-in overlays (product rule 5).
    """
    palette: dict[str, tuple[int, int, int]] = {
        "motorcycle": (0, 200, 255),
        "car": (80, 180, 80),
        "bus": (200, 80, 80),
        "truck": (160, 80, 200),
    }
    for obs in observations:
        left, top, right, bottom = obs.bbox_px
        colour = palette.get(obs.cls, (255, 255, 255))
        cv2.rectangle(frame, (left, top), (right, bottom), colour, 2)
        label = f"#{obs.track_id} {obs.cls} {obs.confidence:.2f}"
        cv2.putText(frame, label, (left, max(0, top - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1, cv2.LINE_AA)
    return frame
