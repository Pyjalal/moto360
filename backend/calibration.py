"""M03 Junction Studio: pixel-to-metre calibration and lane/zone geometry.

Computes a homography from pixel calibration points to real-world metre
coordinates, reports calibration error, and stores junction configuration
(lanes, approach paths, turning zone, conflict zone) keyed by junction and
camera IDs.

The homography maps pixel (u, v) to metre (x, y) ground-plane coordinates.
At least 4 non-collinear point pairs are required.

Product rule: pixel bounding boxes are not metres. This module is the only
place that converts pixel coordinates to ground-plane metres.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

DB_PATH = Path(os.environ.get("MOTO360_DB", "moto360.sqlite3"))


@dataclass(frozen=True)
class CalibrationPoint:
    pixel: tuple[float, float]
    metres: tuple[float, float]


@dataclass
class CalibrationResult:
    homography: np.ndarray  # 3x3, maps pixel → metres
    reprojection_error: float  # mean Euclidean distance in metres

    def pixel_to_metres(self, u: float, v: float) -> tuple[float, float]:
        pt = np.array([u, v, 1.0])
        mapped = self.homography @ pt
        if abs(mapped[2]) < 1e-10:
            return (0.0, 0.0)
        return (float(mapped[0] / mapped[2]), float(mapped[1] / mapped[2]))

    def to_dict(self) -> dict[str, Any]:
        return {
            "homography": self.homography.flatten().tolist(),
            "reprojection_error": round(self.reprojection_error, 4),
        }


@dataclass
class Zone:
    name: str
    polygon_px: list[tuple[float, float]]
    polygon_metres: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class JunctionConfig:
    junction_id: str
    camera_id: str
    calibration: CalibrationResult | None = None
    lanes: list[Zone] = field(default_factory=list)
    approach_paths: list[Zone] = field(default_factory=list)
    turning_zone: Zone | None = None
    conflict_zone: Zone | None = None
    traffic_rule: str = "left-hand"

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "junction_id": self.junction_id,
            "camera_id": self.camera_id,
            "traffic_rule": self.traffic_rule,
            "calibration": self.calibration.to_dict() if self.calibration else None,
            "lanes": [_zone_to_dict(z) for z in self.lanes],
            "approach_paths": [_zone_to_dict(z) for z in self.approach_paths],
            "turning_zone": _zone_to_dict(self.turning_zone) if self.turning_zone else None,
            "conflict_zone": _zone_to_dict(self.conflict_zone) if self.conflict_zone else None,
        }
        return d


def _zone_to_dict(zone: Zone) -> dict[str, Any]:
    return {
        "name": zone.name,
        "polygon_px": [list(p) for p in zone.polygon_px],
        "polygon_metres": [list(p) for p in zone.polygon_metres],
    }


def compute_calibration(points: list[CalibrationPoint]) -> CalibrationResult:
    """Compute homography from pixel to metre coordinates.

    Requires at least 4 non-collinear point pairs. Returns the 3x3
    homography matrix and the mean reprojection error in metres.
    """
    if len(points) < 4:
        raise ValueError("At least 4 calibration points are required")
    src = np.array([[p.pixel[0], p.pixel[1]] for p in points], dtype=np.float32)
    dst = np.array([[p.metres[0], p.metres[1]] for p in points], dtype=np.float32)
    homography, _mask = cv2.findHomography(src, dst, method=cv2.RANSAC, ransacReprojThreshold=5.0)
    if homography is None:
        homography, _mask = cv2.findHomography(src, dst, method=0)
    if homography is None:
        raise ValueError("Homography computation failed; check that points are non-collinear")
    # Compute reprojection error.
    src_h = np.hstack([src, np.ones((len(src), 1))])
    projected = (homography @ src_h.T).T
    projected_xy = projected[:, :2] / projected[:, 2:3]
    errors = np.linalg.norm(projected_xy - dst, axis=1)
    mean_error = float(np.mean(errors))
    return CalibrationResult(homography=homography, reprojection_error=mean_error)


def zone_to_metres(zone: Zone, calibration: CalibrationResult) -> Zone:
    """Convert a zone's pixel polygon to metre coordinates."""
    zone.polygon_metres = [calibration.pixel_to_metres(u, v) for u, v in zone.polygon_px]
    return zone


def point_in_polygon_metres(point_metres: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    """Test whether a metre-space point lies inside a metre-space polygon."""
    if len(polygon) < 3:
        return False
    cnt = len(polygon)
    x, y = point_metres
    inside = False
    j = cnt - 1
    for i in range(cnt):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS junctions ("
        "junction_id TEXT NOT NULL, camera_id TEXT NOT NULL, config TEXT NOT NULL, "
        "PRIMARY KEY (junction_id, camera_id))"
    )
    return db


def save_junction(config: JunctionConfig) -> None:
    with closing(_connect()) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO junctions (junction_id, camera_id, config) VALUES (?, ?, ?)",
            (config.junction_id, config.camera_id, json.dumps(config.to_dict())),
        )


def load_junction(junction_id: str, camera_id: str) -> dict[str, Any] | None:
    with closing(_connect()) as db:
        row = db.execute(
            "SELECT config FROM junctions WHERE junction_id = ? AND camera_id = ?",
            (junction_id, camera_id),
        ).fetchone()
    if row is None:
        return None
    return json.loads(row["config"])


def list_junctions() -> list[dict[str, Any]]:
    with closing(_connect()) as db:
        rows = db.execute("SELECT junction_id, camera_id FROM junctions ORDER BY junction_id, camera_id").fetchall()
    return [{"junction_id": r["junction_id"], "camera_id": r["camera_id"]} for r in rows]


# ---------------------------------------------------------------------------
# T-junction preset (Malaysian left-hand traffic)
# ---------------------------------------------------------------------------


def t_junction_preset(junction_id: str = "MY-001", camera_id: str = "CAM 01") -> dict[str, Any]:
    """Return a default LHT T-junction config with placeholder pixel polygons.

    The metre-space geometry is a standard unsignalised T-junction with one
    lane per direction, minor road joining from the bottom. Pixel coordinates
    are placeholders to be overwritten by the user's calibration frame.
    """
    return {
        "junction_id": junction_id,
        "camera_id": camera_id,
        "traffic_rule": "left-hand",
        "calibration": None,
        "lanes": [
            {"name": "main-eastbound", "polygon_px": [[200, 300], [600, 300], [600, 360], [200, 360]], "polygon_metres": []},
            {"name": "main-westbound", "polygon_px": [[200, 360], [600, 360], [600, 420], [200, 420]], "polygon_metres": []},
            {"name": "minor-southbound", "polygon_px": [[360, 420], [420, 420], [420, 600], [360, 600]], "polygon_metres": []},
        ],
        "approach_paths": [
            {"name": "motorcycle-straight", "polygon_px": [[200, 330], [600, 330], [600, 340], [200, 340]], "polygon_metres": []},
            {"name": "vehicle-turn-right", "polygon_px": [[200, 390], [400, 390], [400, 500], [200, 500]], "polygon_metres": []},
        ],
        "turning_zone": {"name": "turning-zone", "polygon_px": [[380, 380], [460, 380], [460, 460], [380, 460]], "polygon_metres": []},
        "conflict_zone": {"name": "conflict-zone", "polygon_px": [[360, 330], [440, 330], [440, 400], [360, 400]], "polygon_metres": []},
    }
