"""Latency stress test of the warning path, plus a labelled latency budget for the helmet HUD.

    python -m validation.latency_stress            (run from backend/)

MEASURED on this machine (loopback, real FastAPI app + SQLite, real HTTP):
  * POST /warning/deliver round trip at 1, 16 and 64 concurrent senders
  * trigger -> render ACK for a display that polls GET /warning/current, at the
    shipped 500 ms poll interval and at 100 ms

MODELLED (no radio hardware was used; every assumption is written into the output):
  * cellular hop backend -> phone, phone relay, Bluetooth LE notify, HUD render

Loopback numbers are not cellular proof (product rule 7).
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parent.parent
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
BODY = {"junction_id": "MY-001", "camera_id": "CAM 01", "state": "conflict", "reasons": ["stress test"], "ttl_seconds": 5}

# ---- modelled hops for the helmet HUD path (ms). Assumptions, not measurements. ----
MODEL = {
    "vision_frame_ms": {"value": 29, "source": "docs/HANDOFF.md: measured steady-state YOLOv8n + ByteTrack latency on the dev laptop"},
    "frame_wait_ms": {"uniform": [0, 100], "source": "10 frames/s camera: a change is seen up to one frame late"},
    "cellular_one_way_ms": {"lognormal_median": 30, "p99": 150, "source": "ASSUMED public 5G network one-way delay; must be replaced by a field measurement"},
    "phone_relay_ms": {"uniform": [5, 25], "source": "ASSUMED app wake + GATT write on the phone"},
    "ble_notify_ms": {"uniform": [0, 30], "plus": 5, "source": "ASSUMED 30 ms BLE connection interval + 5 ms air/stack time"},
    "hud_render_ms": {"uniform": [2, 12], "source": "ASSUMED ESP32-C3: parse 8 bytes, set LED PWM, start tone, push 64x32 frame over I2C"},
}


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q / 100 * len(v)))]


def summary(ms):
    return {"n": len(ms), "p50": round(pct(ms, 50), 2), "p95": round(pct(ms, 95), 2), "p99": round(pct(ms, 99), 2),
            "max": round(max(ms), 2), "mean": round(sum(ms) / len(ms), 2)}


def start_server(db):
    env = dict(os.environ, MOTO360_DB=db)
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(PORT), "--log-level", "warning"],
                            cwd=BACKEND, env=env)
    for _ in range(100):
        try:
            if httpx.get(BASE + "/health", timeout=0.5).status_code == 200:
                return proc
        except httpx.HTTPError:
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError("backend did not start")


def deliver_load(concurrency, total):
    lat, errors = [], 0
    lock = threading.Lock()

    def worker(n):
        nonlocal errors
        with httpx.Client(timeout=10) as c:
            for _ in range(n):
                t0 = time.perf_counter()
                try:
                    ok = c.post(BASE + "/warning/deliver", json=BODY).status_code == 201
                except httpx.HTTPError:
                    ok = False
                dt = (time.perf_counter() - t0) * 1e3
                with lock:
                    if ok:
                        lat.append(dt)
                    else:
                        errors += 1

    t0 = time.perf_counter()
    with ThreadPoolExecutor(concurrency) as ex:
        list(ex.map(worker, [total // concurrency] * concurrency))
    wall = time.perf_counter() - t0
    return {**summary(lat), "concurrency": concurrency, "errors": errors, "throughput_per_s": round(len(lat) / wall, 1)}


def trigger_to_ack(poll_ms, n, rng):
    """A display client polls for the current warning and ACKs a new one, as RoadsideDisplay.tsx does."""
    seen, got = {}, threading.Event()
    stop = threading.Event()

    def display():
        last = None
        with httpx.Client(timeout=5) as c:
            while not stop.is_set():
                try:
                    w = c.get(BASE + "/warning/current").json()
                    if w and w["event_id"] != last:
                        last = w["event_id"]
                        c.post(BASE + "/warning/ack", json={"event_id": last, "rendered_at": datetime.now(timezone.utc).isoformat()})
                        seen[last] = time.perf_counter()
                        got.set()
                except httpx.HTTPError:
                    pass
                stop.wait(poll_ms / 1e3)

    th = threading.Thread(target=display, daemon=True)
    th.start()
    out, missed = [], 0
    with httpx.Client(timeout=5) as c:
        for _ in range(n):
            time.sleep(rng.uniform(0.05, 0.05 + poll_ms / 1e3 * 1.3))      # random phase against the poll
            got.clear()
            t0 = time.perf_counter()
            eid = c.post(BASE + "/warning/deliver", json=BODY).json()["event_id"]
            deadline = time.time() + 3
            while eid not in seen and time.time() < deadline:
                got.wait(0.05)
            if eid in seen:
                out.append((seen[eid] - t0) * 1e3)
            else:
                missed += 1
    stop.set()
    th.join(2)
    return {**summary(out), "poll_interval_ms": poll_ms, "missed": missed}


def lognormal(rng, median, p99):
    import math
    sigma = math.log(p99 / median) / 2.326
    return median * math.exp(rng.gauss(0, sigma))


def hud_budget(rng, deliver_ms, predictor_ms, n=200_000):
    rows, parts = [], {k: [] for k in ("sense", "decide", "cellular", "phone", "ble", "hud")}
    for _ in range(n):
        p = {
            "sense": MODEL["vision_frame_ms"]["value"] + rng.uniform(*MODEL["frame_wait_ms"]["uniform"]),
            "decide": rng.choice(predictor_ms) + rng.choice(deliver_ms),
            "cellular": lognormal(rng, MODEL["cellular_one_way_ms"]["lognormal_median"], MODEL["cellular_one_way_ms"]["p99"]),
            "phone": rng.uniform(*MODEL["phone_relay_ms"]["uniform"]),
            "ble": rng.uniform(*MODEL["ble_notify_ms"]["uniform"]) + MODEL["ble_notify_ms"]["plus"],
            "hud": rng.uniform(*MODEL["hud_render_ms"]["uniform"]),
        }
        for k, v in p.items():
            parts[k].append(v)
        rows.append(sum(p.values()))
    return {"total_ms": summary(rows), "mean_by_hop_ms": {k: round(sum(v) / len(v), 1) for k, v in parts.items()},
            "samples": [round(x, 1) for x in rng.sample(rows, 4000)]}


def main():
    rng = random.Random(360)
    out_dir = BACKEND.parent / "docs" / "validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        proc = start_server(str(Path(tmp) / "stress.sqlite3"))
        try:
            deliver_load(1, 50)                                             # warm up
            loads = [deliver_load(c, 1920) for c in (1, 16, 64)]
            raw = []
            with httpx.Client(timeout=5) as c:
                for _ in range(500):
                    t0 = time.perf_counter()
                    c.post(BASE + "/warning/deliver", json=BODY)
                    raw.append((time.perf_counter() - t0) * 1e3)
            acks = [trigger_to_ack(p, 120, rng) for p in (500, 100)]
        finally:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
    acc = out_dir / "accuracy.json"
    pred_ms = [json.loads(acc.read_text())["predictor_compute_ms"]["p50"]] if acc.exists() else [0.2]
    res = {
        "measured_on": "loopback, single laptop; NOT a cellular measurement",
        "deliver_post_ms": loads,
        "trigger_to_render_ack_ms": acks,
        "helmet_hud_budget_modelled": {"assumptions": MODEL, **hud_budget(rng, raw, pred_ms)},
    }
    (out_dir / "latency.json").write_text(json.dumps(res, indent=1))
    show = json.loads(json.dumps(res))
    show["helmet_hud_budget_modelled"].pop("samples")
    show["helmet_hud_budget_modelled"].pop("assumptions")
    print(json.dumps(show, indent=1))


if __name__ == "__main__":
    main()
