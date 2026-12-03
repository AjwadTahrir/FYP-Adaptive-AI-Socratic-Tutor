"""Webcam features, the Python side of frontend/src/webcam/features.js.

Both follow ml/feature_spec.json. If you change one, change the other and run
ml/test_features.py and the frontend's `npm test` (both check the same fixture).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Optional

SPEC_PATH = Path(__file__).with_name("feature_spec.json")


def load_spec(path: Path = SPEC_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def feature_names(spec: dict) -> list[str]:
    names = [f"{b}_{s}" for b in spec["blendshapes"] for s in spec["blendshape_stats"]]
    names += [f"{a}_{s}" for a in spec["head_pose"]["angles"] for s in spec["head_pose"]["stats"]]
    return names + ["face_ratio"]


def rotation(matrix) -> list[list[float]]:
    """R[row][col] from a 4x4 matrix given as nested rows (what MediaPipe Python returns
    as a numpy array). For a flat list of 16 use rotation_from_flat with the layout."""
    return [[float(matrix[r][c]) for c in range(3)] for r in range(3)]


def rotation_from_flat(data, layout: str) -> list[list[float]]:
    if layout == "row_major":
        return [[float(data[r * 4 + c]) for c in range(3)] for r in range(3)]
    return [[float(data[c * 4 + r]) for c in range(3)] for r in range(3)]


def head_pose(R) -> dict:
    deg = 180 / math.pi
    return {
        "pitch": math.atan2(R[2][1], R[2][2]) * deg,
        "yaw": math.asin(max(-1.0, min(1.0, -R[2][0]))) * deg,
        "roll": math.atan2(R[1][0], R[0][0]) * deg,
    }


def frame_from_result(result, spec: dict) -> Optional[dict]:
    """One MediaPipe FaceLandmarkerResult -> {"blendshapes", "pose"}, or None when no face."""
    if not result.face_blendshapes or not result.facial_transformation_matrixes:
        return None
    wanted = set(spec["blendshapes"])
    shapes = {c.category_name: c.score for c in result.face_blendshapes[0] if c.category_name in wanted}
    return {"blendshapes": shapes, "pose": head_pose(rotation(result.facial_transformation_matrixes[0]))}


def _stats(xs: list[float]) -> dict:
    n = len(xs)
    mean = sum(xs) / n
    return {"mean": mean,
            "std": math.sqrt(sum((x - mean) ** 2 for x in xs) / n),     # population std, as in JS
            "absmean": sum(abs(x) for x in xs) / n}


def window_features(frames: list[Optional[dict]], spec: dict) -> tuple[float, Optional[list[float]]]:
    """frames: one entry per processed frame (None = no face). Returns (face_ratio, features or None)."""
    faces = [f for f in frames if f]
    face_ratio = len(faces) / len(frames) if frames else 0.0
    if len(faces) < spec["min_face_frames"]:
        return face_ratio, None
    out: list[float] = []
    for b in spec["blendshapes"]:
        s = _stats([f["blendshapes"].get(b, 0.0) for f in faces])
        out += [s[k] for k in spec["blendshape_stats"]]
    for a in spec["head_pose"]["angles"]:
        s = _stats([f["pose"][a] for f in faces])
        out += [s[k] for k in spec["head_pose"]["stats"]]
    out.append(face_ratio)
    return face_ratio, out
