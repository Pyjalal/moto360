"""Monte-Carlo evaluation of the conflict predictor on randomised simulated encounters.

Everything here is SYNTHETIC. It measures how the shipped ``TransparentPredictor``
behaves on a controlled physics model with known ground truth. It is not evidence
of real-world accuracy or of any safety benefit.

    python -m validation.monte_carlo --n 4000        (run from backend/)

Encounter model (metres, same T-junction geometry as the V01-V03 scenarios):
  motorcycle  straight along y = 10 toward the conflict zone at 30-80 km/h
  car         approaches the turn pocket along x = 10 and then
                turn_across  crosses the conflict zone within +/-1.0 s of the motorcycle  (TRUE CONFLICT)
                turn_clear   crosses at least 3 s before the motorcycle arrives          (no conflict)
                waits        stops in the turn pocket until the motorcycle has passed     (no conflict)
                no_turner    drives straight on in the opposite lane                      (no conflict)

Sensing model (stand-in for detection + tracking + calibration):
  10 frames/s, Gaussian position noise, random missed detections, velocity from a
  least-squares fit over the last 0.5 s. A track with no detection for 0.5 s is dropped.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from prediction import TrackSnapshot, TransparentPredictor  # noqa: E402

CONFLICT_ZONE = [(9, 9), (11, 9), (11, 11), (9, 11)]
TURNING_ZONE = [(8, 7), (12, 7), (12, 9), (8, 9)]
JUNCTION = {
    "junction_id": "SIM",
    "camera_id": "SIM",
    "conflict_zone": {"name": "cz", "polygon_metres": CONFLICT_ZONE},
    "turning_zone": {"name": "tz", "polygon_metres": TURNING_ZONE},
}
FPS = 10
VIEW_DISTANCE_M = 70.0          # motorcycle first seen this far before the conflict zone
POS_NOISE_M = 0.25
DROPOUT = 0.05
TRUE_CONFLICT_GAP_S = 1.0
KINDS = ("turn_across", "turn_clear", "waits", "no_turner")


def make_encounter(rng: random.Random, kind: str):
    """Returns (moto_fn, car_fn, t_moto_enter, duration). Each fn maps t -> (x, y)."""
    v_m = rng.uniform(8.3, 22.2)                    # 30-80 km/h
    t_enter = (VIEW_DISTANCE_M - 1.0) / v_m         # reaches x = 9, the zone's near edge

    def moto(t):
        return (10 - VIEW_DISTANCE_M + v_m * t, 10.0)

    if kind == "no_turner":
        v_c = rng.uniform(8, 16)
        x0 = rng.uniform(40, 80)
        return moto, (lambda t: (x0 - v_c * t, 15.0)), t_enter, t_enter + 1.0

    v_in = rng.uniform(4, 9)                        # approach speed into the pocket
    v_turn = rng.uniform(2.5, 5.0)                  # speed through the turn
    if kind == "turn_across":
        t_cross = t_enter + rng.uniform(-TRUE_CONFLICT_GAP_S, TRUE_CONFLICT_GAP_S)
    elif kind == "turn_clear":
        t_cross = t_enter - rng.uniform(3.0, 6.0)
    else:                                           # waits
        t_cross = t_enter + 4.0
    dwell = rng.uniform(0.0, 1.5) if kind != "waits" else None
    t_leave = t_cross - 1.0 / v_turn                # leaves the stop position y = 8 for y = 9
    t_stop = (t_enter - rng.uniform(2.0, 6.0)) if dwell is None else t_leave - dwell
    y_start = 8.0 - v_in * max(t_stop, 0.0)

    def car(t):
        if t < t_stop:
            return (10.0, y_start + v_in * max(t, 0.0)) if t_stop > 0 else (10.0, 8.0)
        if t < t_leave:
            return (10.0, 8.0)
        return (10.0, 8.0 + v_turn * (t - t_leave))

    return moto, car, t_enter, t_enter + 1.0


class Tracker:
    """Noisy detections in, position + fitted velocity out."""

    def __init__(self, rng: random.Random):
        self.rng, self.hist = rng, []

    def observe(self, t, pos):
        if self.rng.random() >= DROPOUT:
            self.hist.append((t, pos[0] + self.rng.gauss(0, POS_NOISE_M), pos[1] + self.rng.gauss(0, POS_NOISE_M)))
        self.hist = [h for h in self.hist if t - h[0] <= 0.5]

    def state(self):
        if len(self.hist) < 3:
            return None
        ts = [h[0] for h in self.hist]
        tm = sum(ts) / len(ts)
        den = sum((a - tm) ** 2 for a in ts)
        out = []
        for k in (1, 2):
            vals = [h[k] for h in self.hist]
            vm = sum(vals) / len(vals)
            slope = sum((a - tm) * (b - vm) for a, b in zip(ts, vals)) / den
            out.append((vm + slope * (ts[-1] - tm), slope))
        return (out[0][0], out[1][0]), (out[0][1], out[1][1])


def run_one(rng: random.Random, kind: str, predictor: TransparentPredictor, timings: list[float]):
    moto, car, t_enter, duration = make_encounter(rng, kind)
    tm, tc = Tracker(rng), Tracker(rng)
    first_amber = first_conflict = None
    for i in range(int(duration * FPS) + 1):
        t = i / FPS
        if t >= t_enter:
            break
        tm.observe(t, moto(t))
        tc.observe(t, car(t))
        now = time.time()
        tracks = []
        for tid, cls, trk in ((1, "motorcycle", tm), (2, "car", tc)):
            s = trk.state()
            if s:
                tracks.append(TrackSnapshot(tid, cls, s[0], s[1], now, 0.9))
        t0 = time.perf_counter()
        d = predictor.predict(tracks, JUNCTION, frame_fresh=True)
        timings.append(time.perf_counter() - t0)
        if d.state in ("caution", "conflict") and first_amber is None:
            first_amber = t
        if d.state == "conflict" and first_conflict is None:
            first_conflict = t
    return {
        "kind": kind,
        "lead_s": None if first_amber is None else t_enter - first_amber,
        "conflict_lead_s": None if first_conflict is None else t_enter - first_conflict,
    }


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q / 100 * len(values)))]


def evaluate(n: int, seed: int = 360) -> dict:
    rng = random.Random(seed)
    predictor = TransparentPredictor()
    timings: list[float] = []
    rows = [run_one(rng, KINDS[i % 4], predictor, timings) for i in range(n)]
    by = {k: [r for r in rows if r["kind"] == k] for k in KINDS}
    conf = by["turn_across"]
    leads = [r["lead_s"] for r in conf if r["lead_s"] is not None]
    false_kinds = ("turn_clear", "no_turner")
    fa = [r for k in false_kinds for r in by[k]]
    tp = len(leads)
    fn = len(conf) - tp
    fp_amber = sum(r["lead_s"] is not None for r in fa)
    out = {
        "synthetic": True,
        "encounters": n,
        "seed": seed,
        "assumptions": {"fps": FPS, "position_noise_m": POS_NOISE_M, "missed_detection_rate": DROPOUT,
                        "view_distance_m": VIEW_DISTANCE_M, "motorcycle_speed_kmh": [30, 80],
                        "true_conflict_gap_s": TRUE_CONFLICT_GAP_S},
        "true_conflicts": {
            "count": len(conf),
            "warned_before_arrival": tp,
            "recall": tp / len(conf),
            "lead_time_s": {"p5": pct(leads, 5), "p50": pct(leads, 50), "p95": pct(leads, 95), "mean": statistics.mean(leads)},
            "warned_with_at_least_s": {str(s): sum(v >= s for v in leads) / len(conf) for s in (1.0, 1.5, 2.0, 2.5, 3.0)},
        },
        "no_conflict": {
            k: {"count": len(by[k]), "amber_shown": sum(r["lead_s"] is not None for r in by[k]),
                "amber_rate": sum(r["lead_s"] is not None for r in by[k]) / len(by[k]),
                "conflict_state_rate": sum(r["conflict_lead_s"] is not None for r in by[k]) / len(by[k])}
            for k in ("turn_clear", "waits", "no_turner")
        },
        "precision_excluding_waiting_cars": tp / (tp + fp_amber) if tp + fp_amber else None,
        "missed_conflicts": fn,
        "predictor_compute_ms": {"p50": pct(timings, 50) * 1e3, "p99": pct(timings, 99) * 1e3, "max": max(timings) * 1e3,
                                 "decisions": len(timings)},
        "lead_times_s": [round(v, 2) for v in leads],
    }
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=360)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "docs" / "validation" / "accuracy.json"))
    a = ap.parse_args()
    res = evaluate(a.n, a.seed)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    show = {k: v for k, v in res.items() if k != "lead_times_s"}
    print(json.dumps(show, indent=1))
