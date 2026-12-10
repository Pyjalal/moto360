"""One capture worker and a bounded, observable playback clock."""

import asyncio
import threading
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import cv2

from vision import VisionPipeline, draw_tracks

PLAYBACK_SPEEDS = (0.25, 0.5, 1, 1.5, 2)
ACTIVE = {"loading", "playing", "paused", "seeking", "buffering"}


class VisionSession:
    def __init__(self):
        self._condition = threading.Condition(threading.RLock())
        self._thread = None
        self.pipeline = None
        self.camera_id = "cam-001"
        self.source = None
        self.playback = "idle"
        self.kind = None
        self.session_id = None
        self.segment_id = 0
        self._generation = 0
        self._sequence = 0
        self._started_at = None
        self._status = {}
        self._capture_epoch = None
        self._frame_size = None
        self._frame = None
        self._history = []
        self._observations = []
        self._seek = None
        self._return_to_pause = False
        self._clock_reset = False
        self._reason = "No video source configured"
        self.position_s = None
        self.source_fps = None
        self.duration_s = None
        self.speed = 1.0
        self.loop = False
        self.demonstration = False
        self.effective_speed = None
        self.prediction = None
        self.analyze = None
        self.publish = None

    @property
    def is_running(self):
        return self.playback in ACTIVE

    def _invalidate(self, *, clear=False):
        self._generation += 1
        self._capture_epoch = None
        self._observations = []
        self.prediction = None
        self._started_at = datetime.now(UTC).isoformat()
        if clear:
            self._frame = None
            self._history = []
            self._frame_size = None

    def start(self, source, camera_id="cam-001", *, loop=False, speed=1.0, demonstration=False):
        live = source.lower().startswith(("rtsp://", "rtsps://"))
        if not live and (Path(source).suffix.lower() != ".mp4" or not Path(source).is_file()):
            raise ValueError("Choose an existing local MP4 or an RTSP source.")
        if live and (demonstration or loop or speed != 1):
            raise ValueError("Live RTSP does not support file playback settings.")
        with self._condition:
            if self._thread is not None and self._thread.is_alive():
                raise RuntimeError("Stop the current source before starting another.")
            self._invalidate(clear=True)
            self.source = f"{urlsplit(source).scheme}://{urlsplit(source).hostname}" if live else source
            self.camera_id = camera_id
            self.kind = "live" if live else "file"
            self.session_id = str(uuid4())
            self.segment_id = 1
            self.playback = "loading"
            self._reason = "Opening camera source"
            self.loop = loop
            self.speed = speed
            self.demonstration = demonstration
            self._seek = None
            self._return_to_pause = False
            self._clock_reset = True
            self.position_s = None
            self.source_fps = None
            self.duration_s = None
            self.effective_speed = None
            self._status = {}
            self._thread = threading.Thread(target=self._run, args=(source, camera_id), daemon=True)
            self._thread.start()

    def stop(self):
        with self._condition:
            self.playback = "stopped"
            self._reason = "Vision session stopped"
            self._invalidate(clear=True)
            self._condition.notify_all()
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=0.75)

    def control(self, action, *, position_s=None, speed=None, loop=None):
        with self._condition:
            if self.kind != "file" or self.playback not in {"playing", "paused", "ended"}:
                raise ValueError("This playback control requires an open MP4.")
            if action == "seek" and position_s is None:
                raise ValueError("Supply a timeline position.")
            if speed is not None:
                self.speed = speed
                self._clock_reset = True
            if loop is not None:
                self.loop = loop
            if action in {"seek", "restart"} or (action == "resume" and self.playback == "ended"):
                self._return_to_pause = action == "seek" and self.playback in {"paused", "ended"}
                target = position_s if action == "seek" else 0
                self._seek = min(int(target * self.source_fps), round(self.duration_s * self.source_fps) - 1)
                self.segment_id += 1
                self._invalidate(clear=True)
                self.playback = "seeking"
                self._clock_reset = True
            elif action == "pause":
                if self.playback == "playing":
                    self._invalidate()
                    self.playback = "paused"
            elif action == "resume" and self.playback == "paused":
                self._invalidate()
                self.playback = "playing"
                self._clock_reset = True
            self._condition.notify_all()
            return self.status()

    def _run(self, source, camera_id):
        cap = None
        try:
            cap = VisionPipeline.open_source(source)
            pipeline = VisionPipeline(camera_id=camera_id)
            fps = cap.get(cv2.CAP_PROP_FPS)
            count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            with self._condition:
                if self.playback == "stopped":
                    return
                if self.kind == "file" and (not 0 < fps < 1000 or not 0 < count < 100_000_000):
                    raise ValueError("The MP4 has no readable frame rate or duration.")
                self.pipeline = pipeline
                self.source_fps = fps if 0 < fps < 1000 else None
                self.duration_s = count / fps if self.kind == "file" else None
                self.playback = "playing"
            self._process(cap, pipeline, fps)
        except (ValueError, RuntimeError, OSError, cv2.error):
            with self._condition:
                if self.playback != "stopped":
                    self.playback = "error"
                    self._invalidate()
                    self._reason = "Could not open or process the source. Check the clip, connection and vision dependencies."
        finally:
            if cap is not None:
                cap.release()
            with self._condition:
                self.pipeline = None
                if self.playback in ACTIVE:
                    self.playback = "error"
                    self._invalidate()
                    self._reason = "Video worker exited unexpectedly"

    def _process(self, cap, pipeline, fps):
        deadline = time.monotonic()
        previous = None
        file_source = self.kind == "file"
        while True:
            with self._condition:
                if self.playback in {"paused", "ended"}:
                    self._condition.wait()
                    continue
                if self.playback == "stopped":
                    return
                if self._clock_reset:
                    deadline = time.monotonic()
                    previous = None
                    self._clock_reset = False
                wait = deadline - time.monotonic()
                if file_source and self._seek is None and wait > 0:
                    self._condition.wait(timeout=wait)
                    continue
                seek = self._seek
                self._seek = None
                generation = self._generation
                segment = self.segment_id
            if seek is not None:
                if not cap.set(cv2.CAP_PROP_POS_FRAMES, seek):
                    raise RuntimeError("Seek failed")
                pipeline.reset()
            index = int(cap.get(cv2.CAP_PROP_POS_FRAMES)) if file_source else None
            ok, image = cap.read()
            captured_at = time.time()
            if not ok:
                with self._condition:
                    if generation != self._generation:
                        continue
                    if file_source and self.loop and self._frame is not None:
                        self.control("restart")
                        continue
                    self.playback = "ended" if file_source and self._frame is not None else "error"
                    self._invalidate()
                    self._reason = "End of video" if self.playback == "ended" else "Source stopped providing frames"
                    if self.playback == "error":
                        return
                continue
            media_s = index / fps if index is not None else None
            observations, status = pipeline.process_frame(image, captured_at, media_s=media_s)
            histories = pipeline.get_tracks()
            decision = self.analyze(self.camera_id, status.to_dict(), histories) if self.analyze else None
            raw_ok, raw = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 75])
            marked = draw_tracks(image.copy(), observations)
            trails = [track["observations"][-25:] for track in histories if track["status"] == "active"]
            for trail in trails:
                points = [((a + c) // 2, (b + d) // 2) for a, b, c, d in (obs["bbox_px"] for obs in trail)]
                for a, b in pairwise(points):
                    cv2.line(marked, a, b, (210, 210, 210), 2, cv2.LINE_AA)
            marked_ok, encoded = cv2.imencode(".jpg", marked, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not raw_ok or not marked_ok:
                continue
            prediction_overlay = (decision or {}).get("overlay", {})
            has_paths = bool(prediction_overlay)
            if has_paths:
                _draw_forecast(image, prediction_overlay)
                _draw_forecast(marked, prediction_overlay)
                path_ok, path_image = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 75])
                combined_ok, combined = cv2.imencode(".jpg", marked, [cv2.IMWRITE_JPEG_QUALITY, 75])
            else:
                path_ok, path_image = True, raw
                combined_ok, combined = True, encoded
            if not path_ok or not combined_ok:
                continue
            with self._condition:
                if generation != self._generation or segment != self.segment_id:
                    continue
                self._sequence += 1
                self._frame = (
                    self._sequence, encoded.tobytes(), raw.tobytes(), combined.tobytes(), path_image.tobytes(),
                )
                self._frame_size = (image.shape[1], image.shape[0])
                self._capture_epoch = captured_at
                self._status = status.to_dict()
                self._observations = [obs.to_dict() for obs in observations]
                self._history = histories
                self.prediction = decision
                self.position_s = media_s
                now = time.monotonic()
                if previous is not None and media_s is not None:
                    self.effective_speed = round((media_s - previous[0]) / max(0.001, now - previous[1]), 2)
                previous = (media_s, now) if media_s is not None else None
                if self.playback == "seeking":
                    self.playback = "paused" if self._return_to_pause else "playing"
                if self.publish and decision:
                    self.publish(self.status(), decision)
                if file_source:
                    deadline = max(deadline + 1 / (fps * self.speed), now)

    def status(self):
        with self._condition:
            result = {
                "state": "unavailable", "reasons": [self._reason], "fps": 0, "processing_latency_ms": 0,
                "active_tracks": 0, "lost_tracks": 0, **self._status,
            }
            fresh = (
                self.playback == "playing" and self._capture_epoch is not None
                and time.time() - self._capture_epoch <= 2.0
            )
            if not fresh:
                result["state"] = "unavailable"
                waiting = self.playback == "playing" and self._capture_epoch is None and self._frame is None
                reason = "Waiting for inference" if waiting else "No fresh camera frame"
                if self.playback != "playing":
                    reason = {"paused": "Playback paused", "seeking": "Seeking", "loading": "Opening source"}.get(
                        self.playback, self._reason,
                    )
                result["reasons"] = [reason]
            visible_playback = "buffering" if self.playback == "playing" and not fresh else self.playback
            return {
                **result, "frame_fresh": fresh, "has_frame": self._frame is not None,
                "running": self.is_running, "source": self.source, "camera_id": self.camera_id,
                "started_at": self._started_at, "session_id": self.session_id, "segment_id": self.segment_id,
                "frame_sequence": self._frame[0] if self._frame else None,
                "kind": self.kind, "playback": visible_playback, "position_s": self.position_s,
                "duration_s": self.duration_s, "source_fps": self.source_fps, "speed": self.speed,
                "loop": self.loop, "effective_speed": self.effective_speed, "demonstration": self.demonstration,
            }

    def tracks(self):
        with self._condition:
            return list(self._history)

    def latest_observations(self):
        with self._condition:
            return list(self._observations)

    def prediction_observations(self):
        with self._condition:
            active_ids = {obs["track_id"] for obs in self._observations}
            return [obs for track in self._history
                    if track["track_id"] in active_ids and track["status"] == "active"
                    for obs in track["observations"][-8:]]

    def latest_jpeg(self, overlay=True):
        with self._condition:
            return self._frame[1 if overlay else 2] if self._frame else None

    def readiness_evidence(self, camera_id):
        with self._condition:
            if camera_id != self.camera_id or self._capture_epoch is None:
                return {}
            return {
                **self.status(), "frame_age_ms": round(max(0, time.time() - self._capture_epoch) * 1000),
                "frame_size": self._frame_size,
            }

    async def mjpeg(self, overlay=True, trajectory=False) -> AsyncIterator[bytes]:
        identity = self.session_id
        last = None
        while True:
            with self._condition:
                frame = self._frame
                if self.session_id != identity or self.playback == "stopped":
                    return
            if frame is not None and frame[0] != last:
                last, *images = frame
                jpeg = images[(0 if overlay else 1) + (2 if trajectory else 0)]
                yield (
                    b"--frame\r\nContent-Type: image/jpeg\r\n"
                    + f"Content-Length: {len(jpeg)}\r\nX-Frame-Sequence: {last}\r\n\r\n".encode()
                    + jpeg + b"\r\n"
                )
            await asyncio.sleep(0.015)


def _draw_forecast(image, geometry):
    zone = geometry.get("zone", [])
    if len(zone) > 2:
        for a, b in zip(zone, zone[1:] + zone[:1]):
            cv2.line(image, a, b, (0, 160, 255), 2, cv2.LINE_AA)
    for points in geometry.get("paths", []):
        for i in range(0, len(points) - 1, 2):
            cv2.line(image, points[i], points[i + 1], (255, 180, 70), 2, cv2.LINE_AA)
    location = geometry.get("conflict")
    if location:
        cv2.drawMarker(image, location, (0, 160, 255), cv2.MARKER_CROSS, 22, 2, cv2.LINE_AA)
