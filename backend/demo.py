"""Live scenario runner (M04 Scenario Lab).

Drives SYNTHETIC vehicles through the real pipeline in real time: noisy
detections -> track fitting -> the shipped ``TransparentPredictor`` -> real
warning delivery (with expiry and render ACK) -> an incident for operator
review. Nothing is pre-scripted: speeds vary run to run, the decision is
computed every frame, and changing a control changes the outcome.

Everything this module produces is labelled ``synthetic``. It is a way to
show the system working without road footage; it is not evidence of
real-world accuracy.
"""

from __future__ import annotations

import random
import threading
import time
from typing import Any

from incident import create_incident
from prediction import Predictor, TrackSnapshot, TransparentPredictor
from warning import deliver_warning

JUNCTION_ID = "SIM-T1"
CAMERA_ID = "SIM-CAM"
CONFLICT_ZONE = [(9, 9), (11, 9), (11, 11), (9, 11)]
TURNING_ZONE = [(8, 7), (12, 7), (12, 9), (8, 9)]
JUNCTION = {
    "junction_id": JUNCTION_ID,
    "camera_id": CAMERA_ID,
    "conflict_zone": {"name": "conflict zone", "polygon_metres": CONFLICT_ZONE},
    "turning_zone": {"name": "turn pocket", "polygon_metres": TURNING_ZONE},
}
FPS = 10
VIEW_DISTANCE_M = 70.0
POS_NOISE_M = 0.25
DROPOUT = 0.05
WARNING_TTL_S = 2.0
WARNING_REFRESH_S = 1.0
CAR_STOPPED_MS = 1.0  # below this the car counts as waiting
HOLD_S = 1.0  # an amber decision is held this long so detection noise cannot make it flicker

SCENARIOS: dict[str, dict[str, str]] = {
    "V01": {"kind": "no_turner", "title": "Normal traffic", "description": "Car drives straight on in the other lane. Expected: no caution."},
    "V02": {"kind": "turn_across", "title": "Dangerous turn", "description": "Car turns across the motorcycle's path. Expected: caution, then conflict."},
    "V03": {"kind": "waits", "title": "Car waits", "description": "Car stops in the turn pocket until the motorcycle has passed. Expected: caution; conflict may show briefly while the car is still rolling in."},
}


def build_encounter(kind: str, moto_kmh: float, gap_s: float, rng: random.Random):
    """Returns (moto_fn, car_fn, t_enter, duration). Each fn maps t -> (x, y) in metres."""
    v_m = moto_kmh / 3.6
    t_enter = (VIEW_DISTANCE_M - 1.0) / v_m

    def moto(t: float) -> tuple[float, float]:
        return (10 - VIEW_DISTANCE_M + v_m * t, 10.0)

    if kind == "no_turner":
        v_c = rng.uniform(9, 14)
        x0 = rng.uniform(45, 70)
        return moto, (lambda t: (x0 - v_c * t, 15.0)), t_enter, t_enter + 1.5

    v_in = rng.uniform(5, 8)
    v_turn = rng.uniform(3.0, 4.5)
    if kind == "turn_across":
        t_cross = t_enter + gap_s
        t_leave = t_cross - 1.0 / v_turn
        t_stop = t_leave - rng.uniform(0.2, 1.0)
    else:  # waits
        t_leave = t_enter + 1.2
        t_stop = t_enter - rng.uniform(2.5, 4.5)
    y_start = 8.0 - v_in * max(t_stop, 0.0)

    def car(t: float) -> tuple[float, float]:
        if t < t_stop:
            return (10.0, y_start + v_in * max(t, 0.0))
        if t < t_leave:
            return (10.0, 8.0)
        return (10.0, 8.0 + v_turn * (t - t_leave))

    return moto, car, t_enter, t_enter + 1.5


class _Tracker:
    """Noisy detections in, position and least-squares velocity out."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.hist: list[tuple[float, float, float]] = []

    def observe(self, t: float, pos: tuple[float, float]) -> None:
        if self.rng.random() >= DROPOUT:
            self.hist.append((t, pos[0] + self.rng.gauss(0, POS_NOISE_M), pos[1] + self.rng.gauss(0, POS_NOISE_M)))
        self.hist = [h for h in self.hist if t - h[0] <= 0.5]

    def state(self) -> tuple[tuple[float, float], tuple[float, float]] | None:
        if len(self.hist) < 3:
            return None
        ts = [h[0] for h in self.hist]
        tm = sum(ts) / len(ts)
        den = sum((a - tm) ** 2 for a in ts)
        out = []
        for k in (1, 2):
            vals = [h[k] for h in self.hist]
            vm = sum(vals) / len(vals)
            slope = sum((a - tm) * (b - vm) for a, b in zip(ts, vals, strict=True)) / den
            out.append((vm + slope * (ts[-1] - tm), slope))
        return (out[0][0], out[1][0]), (out[0][1], out[1][1])


IDLE: dict[str, Any] = {
    "running": False,
    "synthetic": True,
    "scenario": None,
    "tracks": [],
    "decision": {"state": "unavailable", "reasons": ["No scenario running"], "inputs": {}},
    "junction": {"conflict_zone": CONFLICT_ZONE, "turning_zone": TURNING_ZONE, "view_distance_m": VIEW_DISTANCE_M},
    "scenarios": [{"id": k, **v} for k, v in SCENARIOS.items()],
}


class DemoRunner:
    def __init__(self, predictor: Predictor | None = None) -> None:
        self._predictor = predictor or TransparentPredictor()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._state: dict[str, Any] = dict(IDLE)

    # ---- control -------------------------------------------------------
    def start(self, scenario_id: str, moto_kmh: float | None = None, gap_s: float = 0.0, loop: bool = True) -> dict[str, Any]:
        if scenario_id not in SCENARIOS:
            raise ValueError(f"Unknown scenario '{scenario_id}'")
        if moto_kmh is not None and not 20 <= moto_kmh <= 110:
            raise ValueError("moto_kmh must be between 20 and 110")
        if not -1.5 <= gap_s <= 1.5:
            raise ValueError("gap_s must be between -1.5 and 1.5")
        self.stop()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(scenario_id, moto_kmh, gap_s, loop, self._stop), daemon=True)
        self._thread.start()
        return self.state()

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2)
        self._thread = None
        with self._lock:
            self._state = dict(IDLE)
        return self.state()

    def state(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    @property
    def running(self) -> bool:
        return bool(self.state()["running"])

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def decision(self) -> dict[str, Any]:
        return self.state()["decision"]

    # ---- the loop --------------------------------------------------------
    def _run(self, scenario_id: str, moto_kmh: float | None, gap_s: float, loop: bool, stop: threading.Event) -> None:
        rng = random.Random()
        run_index = 0
        while not stop.is_set():
            run_index += 1
            speed = moto_kmh if moto_kmh is not None else rng.uniform(40, 75)
            # One incident per start, not one per loop: a looping demo must not flood the operator queue.
            self._run_once(scenario_id, speed, gap_s, run_index, rng, stop, record_incident=run_index == 1)
            if not loop:
                break
            stop.wait(1.5)
        if not stop.is_set():
            with self._lock:
                self._state = dict(IDLE)

    def _run_once(self, scenario_id: str, moto_kmh: float, gap_s: float, run_index: int, rng: random.Random, stop: threading.Event, record_incident: bool = True) -> None:
        kind = SCENARIOS[scenario_id]["kind"]
        moto, car, t_enter, duration = build_encounter(kind, moto_kmh, gap_s, rng)
        trackers = {1: ("motorcycle", moto, _Tracker(rng)), 2: ("car", car, _Tracker(rng))}
        first_amber: float | None = None
        last_delivery = -10.0
        last_state = "monitor"
        held: dict[str, Any] | None = None
        held_until = -1.0
        events: list[dict[str, Any]] = []
        incident_id: str | None = None if record_incident else "not recorded (repeat run)"
        started = time.perf_counter()
        frame = 0
        while not stop.is_set():
            t = frame / FPS
            if t > duration:
                break
            wake = started + t
            delay = wake - time.perf_counter()
            if delay > 0 and stop.wait(delay):
                break
            now = time.time()
            snapshots: list[TrackSnapshot] = []
            shown: list[dict[str, Any]] = []
            for tid, (cls, path, tracker) in trackers.items():
                truth = path(t)
                tracker.observe(t, truth)
                fitted = tracker.state()
                if fitted is not None:
                    snapshots.append(TrackSnapshot(tid, cls, fitted[0], fitted[1], now, 0.9))
                shown.append({
                    "track_id": tid, "class": cls,
                    "position_m": [round(truth[0], 2), round(truth[1], 2)],
                    "estimate_m": [round(fitted[0][0], 2), round(fitted[0][1], 2)] if fitted else None,
                    "speed_kmh": round(((fitted[1][0] ** 2 + fitted[1][1] ** 2) ** 0.5) * 3.6, 1) if fitted else None,
                    "velocity_ms": [round(fitted[1][0], 2), round(fitted[1][1], 2)] if fitted else None,
                })
            t0 = time.perf_counter()
            decision = self._predictor.predict(snapshots, JUNCTION, frame_fresh=True).to_dict()
            decide_ms = (time.perf_counter() - t0) * 1e3
            decision["inputs"]["source"] = f"synthetic scenario {scenario_id}"
            rank = {"monitor": 0, "caution": 1, "conflict": 2}
            if decision["state"] in ("caution", "conflict"):
                if held is None or t >= held_until or rank[decision["state"]] >= rank.get(held["state"], 0):
                    held = decision
                else:
                    decision = held          # do not step down from conflict to caution inside the hold
                held_until = t + HOLD_S
            elif decision["state"] == "monitor" and held is not None and t < t_enter:
                # Once warned, stay warned until the hazard has cleared: the car has to be
                # stopped for the hold time. A turning car's arrival estimate swings while it
                # brakes, and a warning that blinks off mid-approach is worse than none.
                car_speed = next(((s.velocity_metres_s[0] ** 2 + s.velocity_metres_s[1] ** 2) ** 0.5 for s in snapshots if s.track_id == 2), 0.0)
                if car_speed >= CAR_STOPPED_MS:
                    held_until = t + HOLD_S
                if t < held_until:
                    decision = {**held, "reasons": [*held["reasons"], "Held: the car has not stopped and the rider has not passed"]}
            if decision["state"] != last_state:
                events.append({"t": round(t, 1), "kind": decision["state"], "text": decision["reasons"][0]})
            amber = decision["state"] in ("caution", "conflict") and t < t_enter
            warning_event_id = None
            if amber:
                if first_amber is None:
                    first_amber = t
                if decision["state"] != last_state or t - last_delivery >= WARNING_REFRESH_S:
                    try:
                        warning = deliver_warning(JUNCTION_ID, CAMERA_ID, decision["state"], decision["reasons"], ttl_seconds=WARNING_TTL_S)
                        warning_event_id = warning["event_id"]
                        if last_delivery < 0:
                            events.append({"t": round(t, 1), "kind": "warning", "text": "Warning delivered to roadside sign and helmet relay"})
                        last_delivery = t
                    except (ValueError, OSError):
                        pass
                if decision["state"] == "conflict" and incident_id is None:
                    try:
                        incident_id = create_incident(
                            junction_id=JUNCTION_ID, camera_id=CAMERA_ID, risk_level="conflict",
                            warning_event_id=warning_event_id,
                            snapshot={"synthetic": True, "scenario": scenario_id, "run": run_index,
                                      "reasons": decision["reasons"], "inputs": decision["inputs"], "tracks": shown},
                        )["incident_id"]
                        events.append({"t": round(t, 1), "kind": "incident", "text": "Incident opened for operator review"})
                    except (ValueError, OSError, KeyError):
                        incident_id = "unrecorded"
            last_state = decision["state"]
            with self._lock:
                self._state = {
                    **IDLE,
                    "running": True,
                    "scenario": {"id": scenario_id, **SCENARIOS[scenario_id]},
                    "run": run_index,
                    "t": round(t, 2),
                    "t_enter": round(t_enter, 2),
                    "time_to_conflict_point_s": round(max(0.0, t_enter - t), 2),
                    "moto_kmh": round(moto_kmh, 1),
                    "gap_s": gap_s,
                    "tracks": shown,
                    "decision": decision,
                    "decide_ms": round(decide_ms, 3),
                    "first_warning_t": first_amber,
                    "lead_time_s": None if first_amber is None else round(t_enter - first_amber, 2),
                    "incident_id": incident_id,
                    "passed": t >= t_enter,
                    "events": list(events),
                }
            frame += 1
