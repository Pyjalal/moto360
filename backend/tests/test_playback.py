import asyncio
import time

import cv2
import numpy as np
from fastapi.testclient import TestClient

import main
from calibration import CalibrationResult
from vision import Observation, VisionPipeline


def eventually(check, timeout=8):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        value = check()
        if value:
            return value
        time.sleep(0.03)
    assert False, "playback state did not arrive before timeout"


def test_mp4_controls_change_real_frames_and_reset_the_segment(tmp_path):
    clip = tmp_path / "clock.mp4"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"mp4v"), 10, (128, 96))
    for index in range(30):
        writer.write(np.full((96, 128, 3), 20 + 7 * index, dtype=np.uint8))
    writer.release()
    with TestClient(main.app) as client:
        status = lambda: client.get("/vision/status").json()
        def control(value):
            response = client.post("/vision/playback", json=value)
            assert response.status_code == 200, response.text
            return response.json()
        try:
            assert client.post("/vision/start", json={"source": str(clip)}).status_code == 200
            first = eventually(lambda: (s := status())["has_frame"] and s)
            assert first["source_fps"] == 10 and first["duration_s"] == 3
            async def read_frames():
                feed = main.session.mjpeg()
                try:
                    return [await asyncio.wait_for(anext(feed), 3) for _ in range(2)]
                finally:
                    await feed.aclose()
            a, b = asyncio.run(read_frames())
            assert a.startswith(b"--frame\r\n") and b.startswith(b"--frame\r\n")
            assert a.split(b"\r\n\r\n", 1)[1] != b.split(b"\r\n\r\n", 1)[1]
            blocked = client.post("/vision/start", json={"source": str(clip)})
            assert blocked.status_code == 409
            paused = control({"action": "pause"})
            jpeg = client.get("/vision/frame").content
            time.sleep(0.2)
            assert status()["position_s"] == paused["position_s"]
            assert client.get("/vision/frame").content == jpeg
            control({"action": "seek", "position_s": 2.0})
            sought = eventually(lambda: (s := status())["has_frame"] and s["position_s"] == 2 and s)
            assert sought["segment_id"] != first["segment_id"]
            assert sought["session_id"] == first["session_id"]
            assert client.get("/vision/frame").content != jpeg
            assert sought["playback"] == "paused"
            control({"action": "resume", "speed": 2})
            ended = eventually(lambda: (s := status())["playback"] == "ended" and s)
            assert ended["position_s"] == 2.9
            assert client.get("/vision/frame").status_code == 200
            control({"action": "configure", "loop": True})
            control({"action": "seek", "position_s": 2.8})
            eventually(lambda: status()["position_s"] == 2.8)
            segment = status()["segment_id"]
            control({"action": "resume"})
            assert eventually(lambda: (s := status())["segment_id"] > segment and s["has_frame"] and s)["position_s"] < 1
        finally:
            client.post("/vision/stop")


def test_calibrated_speed_uses_media_time_not_inference_clock():
    records = [
        {"track_id": 1, "class": "car", "bbox_px": [x, 0, x + 2, 2], "confidence": 0.9,
         "observed_at": f"2026-01-01T00:00:0{index}+00:00", "media_s": index / 5}
        for index, x in enumerate((0, 3, 6))
    ]
    track, = main._observations_to_snapshots(records, CalibrationResult(np.eye(3), 0))
    assert round(track.speed, 4) == 15


def test_edge_exit_and_occlusion_expire_differently():
    pipeline = object.__new__(VisionPipeline)
    pipeline._tracks = {}
    pipeline._archive = []
    def obs(track, time_s, x):
        return Observation("test", "2026-01-01T00:00:00+00:00", track, "car", 0.9,
                           (x, 20, x + 8, 40), time_s, time_s)
    for stamp, edge in [(0.1, 8), (0.2, 1)]:
        detections = [obs(1, stamp, edge), obs(2, stamp, 40)]
        pipeline._update_tracks(detections, stamp)
    pipeline._retire_tracks([], 0.4, (100, 100))
    assert {track["track_id"]: track["status"] for track in pipeline.get_tracks()} == {1: "exited", 2: "occluded"}
    pipeline._retire_tracks([], 0.8, (100, 100))
    assert pipeline._lifecycle[2] == "lost"
    pipeline._retire_tracks([], 2.5, (100, 100))
    assert pipeline._lifecycle == {}
    assert {track["status"] for track in pipeline.get_tracks()} == {"exited", "archived"}
