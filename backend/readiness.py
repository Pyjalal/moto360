from datetime import UTC, datetime
from math import dist, isfinite
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field

from calibration import CalibrationResult, point_in_polygon_metres


class ReadinessInput(BaseModel):
    junction_id: str = Field(min_length=1, max_length=50)
    camera_id: str = Field(min_length=1, max_length=50)
    entry_px: tuple[float, float]
    conflict_px: tuple[float, float]
    speed_kmh: float = Field(gt=0, le=200)
    visibility: Literal["clear", "limited", "unassessed"]
    delivery_budget_ms: float | None = Field(default=None, ge=0, le=60000)


# Screening criteria for the prototype. These are not deployment standards.
SCREENING = {"max_calibration_error_m": 1.0, "min_track_continuity": 1.0, "min_warning_lead_s": 2.0}


def _approach_distance(request: ReadinessInput, config: dict, frame_size: tuple[int, int] | None) -> float:
    points = [request.entry_px, request.conflict_px]
    if not all(isfinite(n) and n >= 0 for point in points for n in point):
        raise ValueError("Coverage points must be finite, non-negative pixel coordinates.")
    if frame_size and any(x >= frame_size[0] or y >= frame_size[1] for x, y in points):
        raise ValueError("Both points must be inside the current camera frame.")
    calibration = config["calibration"]
    matrix = np.array(calibration["homography"]).reshape((3, 3))
    denominators = [float(matrix[2] @ [*point, 1]) for point in points]
    if any(abs(value) < 1e-10 for value in denominators) or denominators[0] * denominators[1] <= 0:
        raise ValueError("The approach crosses the calibration horizon.")
    transform = CalibrationResult(matrix, calibration["reprojection_error"])
    entry, conflict = [transform.pixel_to_metres(*point) for point in points]
    polygon = (config.get("conflict_zone") or {}).get("polygon_metres", [])
    if not point_in_polygon_metres(conflict, polygon) or point_in_polygon_metres(entry, polygon):
        raise ValueError("Mark the visible approach outside the conflict zone and a point just inside its near edge.")
    distance = dist(entry, conflict)
    if not isfinite(distance) or distance <= 0:
        raise ValueError("The calibrated approach must have a positive finite length.")
    return distance


def assess_camera(request: ReadinessInput, config: dict | None, evidence: dict) -> dict[str, Any]:
    missing = []
    review = []
    calibration = (config or {}).get("calibration")
    error = calibration["reprojection_error"] if calibration else None
    frame_size = evidence.get("frame_size")
    frame_fresh = evidence.get("frame_fresh", False)
    distance = None
    if error is None or not isfinite(error):
        error = None
        missing.append("Save a calibrated junction for this camera.")
    else:
        try:
            distance = _approach_distance(request, config, frame_size)
        except ValueError as exc:
            missing.append(str(exc))
        if error > SCREENING["max_calibration_error_m"]:
            review.append("Calibration reprojection error exceeds the screening threshold.")
    if request.visibility == "unassessed":
        missing.append("Assess visibility along the marked approach.")
    elif request.visibility == "limited":
        review.append("Visibility is limited along the marked approach.")
    active = evidence.get("active_tracks")
    lost = evidence.get("lost_tracks")
    continuity = None
    if frame_fresh and active is not None and lost is not None and active + lost > 0:
        continuity = active / (active + lost)
        if continuity < SCREENING["min_track_continuity"]:
            review.append("Current track continuity is below the screening threshold.")
    else:
        missing.append("No current track evidence for this camera.")
    if not frame_fresh:
        missing.append("No fresh frame from this camera.")
    if request.delivery_budget_ms is None:
        missing.append("Enter an assumed delivery budget to estimate warning lead time.")
    observable = distance / (request.speed_kmh / 3.6) if distance is not None else None
    processing = evidence.get("processing_latency_ms") if frame_fresh else None
    lead = None
    if observable is not None and processing is not None and request.delivery_budget_ms is not None:
        lead = max(0.0, observable - (processing + request.delivery_budget_ms) / 1000)
        if lead < SCREENING["min_warning_lead_s"]:
            review.append("Estimated warning lead is below the screening threshold.")
    classification = "insufficient evidence" if missing else "review placement" if review else "candidate"
    return {
        "assessed_at": datetime.now(UTC).isoformat(),
        **request.model_dump(mode="json"),
        "classification": classification,
        "reasons": missing + review or ["Available evidence meets the prototype screening criteria."],
        "observable_distance_m": distance,
        "observable_time_s": observable,
        "calibration_error_m": error,
        "frame_fresh": frame_fresh,
        "frame_age_ms": evidence.get("frame_age_ms"),
        "frame_size": frame_size,
        "active_tracks": active,
        "lost_tracks": lost,
        "track_continuity": continuity,
        "processing_latency_ms": processing,
        "achievable_warning_lead_s": lead,
        "screening_thresholds": SCREENING,
        "limitations": [
            "Distance is the straight ground-plane segment from the first continuously visible point to the conflict zone.",
            "Visibility is reported by the assessor. Track continuity is active divided by active plus lost tracks currently retained.",
            "Lead time is a coverage-based upper estimate using recent processing time and the assumed delivery budget.",
            "Screening requires at most 1 m calibration error, no currently lost tracks and at least 2 s estimated lead.",
            "Prototype assessment only. It does not certify the camera or establish safe driver reaction.",
        ],
    }
