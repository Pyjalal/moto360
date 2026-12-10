"""Reproducible benchmark on the frozen controlled holdout."""

import argparse
import csv
import gzip
import json
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from math import dist, hypot
from pathlib import Path
from random import Random
from statistics import mean

from prediction import Decision, TrackSnapshot, TransparentPredictor
from simulation import CONFLICT_ZONE, START_EPOCH, TURNING_ZONE
from validation.monte_carlo import DROPOUT, POS_NOISE_M, Tracker
from warning import DEFAULT_TTL_SECONDS, is_expired

FIXTURE = Path(__file__).resolve().parents[2] / "data" / "performance-heldout-v1.csv"
FPS = 10
MODELS = ("A", "B", "C")
WARNING_STATES = {"caution", "conflict"}
JUNCTION = {
    "conflict_zone": {"polygon_metres": CONFLICT_ZONE},
    "turning_zone": {"polygon_metres": TURNING_ZONE},
}
BASELINE_HORIZON_S = 5
BASELINE_DISTANCE_M = 2


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, UTC).isoformat()


def _count(count: int, total: int) -> dict:
    return {"count": count, "total": total}


def _mean(values: list[float]) -> dict:
    return {"mean": round(mean(values), 4) if values else None, "samples": len(values)}


def _baseline_a(moto: TrackSnapshot) -> Decision:
    x, y = moto.position_metres
    vx, vy = moto.velocity_metres_s
    approaching = x < 9 and (10 - x) * vx + (10 - y) * vy > 0
    return Decision("caution" if approaching else "monitor", [
        "Motorcycle approaching the junction" if approaching else "No approaching motorcycle",
    ])


def _baseline_b(moto: TrackSnapshot, car: TrackSnapshot) -> Decision:
    dx, dy = (a - b for a, b in zip(moto.position_metres, car.position_metres))
    vx, vy = (a - b for a, b in zip(moto.velocity_metres_s, car.velocity_metres_s))
    speed_sq = vx * vx + vy * vy
    closest = -(dx * vx + dy * vy) / speed_sq if speed_sq else 0
    t = min(BASELINE_HORIZON_S, max(0, closest))
    separation = hypot(dx + vx * t, dy + vy * t)
    approaching = (dx * vx + dy * vy) < 0
    state = "conflict" if approaching and separation <= BASELINE_DISTANCE_M else "monitor"
    return Decision(state, ["Fixed-velocity closest approach"], {"closest_m": separation, "closest_s": t})


def _modeled_delivery(warn_t: float | None, delay_ms: int | None) -> dict | None:
    if warn_t is None:
        return None
    trigger = START_EPOCH + warn_t
    expires = _iso(trigger + DEFAULT_TTL_SECONDS)
    arrival = _iso(trigger + delay_ms / 1000) if delay_ms is not None else None
    if arrival is None:
        outcome = "dropped"
    else:
        outcome = "expired" if is_expired({"expires_at": expires}, now=datetime.fromisoformat(arrival)) else "accepted"
    return {
        "trigger_at": _iso(trigger), "scheduled_arrival_at": arrival, "expires_at": expires,
        "modeled_delay_ms": delay_ms, "outcome": outcome,
    }


def _evaluate_case(case: dict, predictor: TransparentPredictor) -> dict:
    distance = float(case["distance_m"])
    moto_speed = float(case["moto_mps"])
    car_speed = float(case["car_mps"])
    entry = distance / moto_speed
    car_entry = entry + float(case["offset_s"])
    path = case["path"]
    overlap_start = max(entry, car_entry)
    overlap_end = min(entry + 2 / moto_speed, car_entry + 2 / car_speed)
    conflict = overlap_start if path != "straight" and overlap_start < overlap_end else None
    visibility_loss = float(case["visibility_loss_s"]) if case["visibility_loss_s"] else None
    delay = int(case["transport_delay_ms"]) if case["transport_delay_ms"] else None
    trackers = [Tracker(Random(int(case["seed"]) + index * 10000)) for index in range(2)]

    frames = []
    warning_times: dict[str, float | None] = dict.fromkeys(MODELS)
    conflict_times: dict[str, float | None] = dict.fromkeys(MODELS)
    detected = continuity = 0
    errors = []
    preceding: set[int] = set()
    for index in range(int((entry + 1.5) * FPS) + 1):
        t = index / FPS
        epoch = START_EPOCH + t
        visible = visibility_loss is None or t < visibility_loss
        moto = (9 - distance + moto_speed * t, 10.0)
        car_y = 9 + car_speed * (t - car_entry)
        car = (40 - car_speed * t, 15.0) if path == "straight" else (
            10.0, max(8.0, car_y) if path == "wait" else car_y,
        )
        observations = []
        detections = []
        for track_id, (tracker, point) in enumerate(zip(trackers, (moto, car)), start=1):
            if not visible:
                continue
            tracker.observe(t, point)
            if tracker.hist and tracker.hist[-1][0] == t:
                detected += 1
                observed = tracker.hist[-1][1:]
                detections.append({"track_id": track_id, "position_metres": observed})
            state = tracker.state()
            if state is not None:
                position, velocity = state
                observed_t = tracker.hist[-1][0]
                if observed_t == t:
                    errors.append(dist(position, point))
                observations.append(TrackSnapshot(
                    track_id, "motorcycle" if track_id == 1 else "car", position, velocity,
                    START_EPOCH + observed_t, 1.0,
                ))
        current = {track.track_id for track in observations}
        continuity += len(current & preceding)
        preceding = current
        usable = visible and len(observations) == 2
        if usable:
            decisions = {
                "A": _baseline_a(observations[0]), "B": _baseline_b(*observations),
                "C": predictor.predict(observations, JUNCTION, True, now=epoch),
            }
        else:
            reason = "Controlled visibility failure" if not visible else "Incomplete controlled track history"
            decisions = {model: Decision("unavailable", [reason]) for model in MODELS}
        for model, decision in decisions.items():
            if decision.state in WARNING_STATES and warning_times[model] is None:
                warning_times[model] = t
            if decision.state == "conflict" and conflict_times[model] is None:
                conflict_times[model] = t
        frames.append({
            "epoch": epoch, "t_s": t, "visible": visible, "truth": {"1": moto, "2": car},
            "detections": detections, "observations": [asdict(track) for track in observations],
            "predictions": {model: decision.to_dict() for model, decision in decisions.items()},
        })
    return {
        "case_id": case["case_id"], "category": case["category"], "configuration": case,
        "conflict_t_s": conflict, "frames": frames,
        "sensing": {
            "detection": _count(detected, len(frames) * 2),
            "track_continuity": _count(continuity, (len(frames) - 1) * 2),
            "position_error_m": _mean(errors),
        },
        "outcomes": {
            model: {
                "first_warning_t_s": warning_times[model], "first_conflict_state_t_s": conflict_times[model],
                "delivery": _modeled_delivery(warning_times[model], delay),
            }
            for model in MODELS
        },
    }


def _metrics(cases: list[dict], model: str) -> dict:
    positive = [row for row in cases if row["category"] == "dangerous"]
    negative = [row for row in cases if row["category"] == "normal_safe"]
    outcomes = [row["outcomes"][model] for row in cases]
    leads = [
        row["conflict_t_s"] - t for row in positive
        if (t := row["outcomes"][model]["first_warning_t_s"]) is not None and t < row["conflict_t_s"]
    ]
    deliveries = [outcome["delivery"] for outcome in outcomes if outcome["delivery"] is not None]
    accepted = [delivery for delivery in deliveries if delivery["outcome"] == "accepted"]
    abstentions = sum(frame["predictions"][model]["state"] == "unavailable" for row in cases for frame in row["frames"])
    true_conflict_states = sum(
        (t := row["outcomes"][model]["first_conflict_state_t_s"]) is not None and t < row["conflict_t_s"]
        for row in positive
    )
    return {
        "recall": _count(len(leads), len(positive)),
        "conflict_state_recall": _count(true_conflict_states, len(positive)),
        "false_warnings": _count(sum(row["outcomes"][model]["first_warning_t_s"] is not None for row in negative), len(negative)),
        "lead_time_s": _mean(leads),
        "delivery_success": _count(len(accepted), len(deliveries)),
        "delivery_delay_ms": _mean([d["modeled_delay_ms"] for d in accepted]),
        "expiry_count": sum(d["outcome"] == "expired" for d in deliveries),
        "abstention": _count(abstentions, sum(len(row["frames"]) for row in cases)),
    }


@lru_cache(maxsize=1)
def evaluate_holdout() -> dict:
    text = FIXTURE.read_text(encoding="utf-8")
    predictor = TransparentPredictor()
    cases = [_evaluate_case(case, predictor) for case in csv.DictReader(text.splitlines())]
    counts = Counter(case["category"] for case in cases)
    if len({case["case_id"] for case in cases}) != 30 or counts != {
        "dangerous": 10, "normal_safe": 10, "visibility_failure": 5, "connectivity_failure": 5,
    }:
        raise ValueError("Unexpected case IDs or category counts in the frozen holdout.")
    if any(
        (case["category"] == "dangerous" and case["conflict_t_s"] is None)
        or (case["category"] == "normal_safe" and case["conflict_t_s"] is not None)
        for case in cases
    ):
        raise ValueError("Frozen case category does not match physical occupancy.")
    position_stats = [case["sensing"]["position_error_m"] for case in cases]
    error_samples = sum(stat["samples"] for stat in position_stats)
    return {
        "dataset": FIXTURE.name, "dataset_sha256": sha256(text.encode()).hexdigest(), "controlled": True,
        "case_counts": dict(counts), "junction": JUNCTION, "fps": FPS, "warning_ttl_s": DEFAULT_TTL_SECONDS,
        "assumptions": {"position_noise_m": POS_NOISE_M, "per_object_dropout": DROPOUT,
                        "baseline_b_threshold_m": BASELINE_DISTANCE_M, "baseline_b_horizon_s": BASELINE_HORIZON_S},
        "models": {model: _metrics(cases, model) for model in MODELS},
        "position_error_m": {
            "mean": round(sum(stat["mean"] * stat["samples"] for stat in position_stats if stat["samples"])
                          / error_samples, 4) if error_samples else None,
            "samples": error_samples,
        },
        "sensing": {
            metric: {
                label: sum(case["sensing"][metric][label] for case in cases) for label in ("count", "total")
            }
            for metric in ("detection", "track_continuity")
        },
        "cases": cases,
    }


def _epoch(value: str | None) -> float | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.timestamp() if stamp.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def summarize_recorded_transport(rows: list[dict]) -> dict:
    modes = {}
    for mode in ("local", "relay"):
        samples = [row for row in rows if row["mode"] == mode]
        delays, rtts = [], []
        successes = expired = 0
        for row in samples:
            trigger, delivered, ack, expiry = (
                _epoch(row[key]) for key in ("trigger_at", "delivery_at", "render_ack_at", "expires_at")
            )
            late = expiry is not None and any(t is not None and t >= expiry for t in (delivered, ack))
            expired += late
            if trigger is not None and delivered is not None and delivered >= trigger:
                delays.append((delivered - trigger) * 1000)
            if not row["failed"] and not late and trigger is not None and ack is not None and ack >= trigger:
                successes += 1
                rtts.append((ack - trigger) * 1000)
        modes[mode] = {
            "success": _count(successes, len(samples)), "expiry_count": expired,
            "delivery_delay_ms": _mean(delays), "trigger_to_ack_ms": _mean(rtts),
        }
    return {"modes": modes, "samples": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="JSON or .gz output path")
    args = parser.parse_args()
    data = json.dumps(evaluate_holdout(), separators=(",", ":"), allow_nan=False).encode()
    args.out.write_bytes(gzip.compress(data, mtime=0) if args.out.suffix == ".gz" else data)
