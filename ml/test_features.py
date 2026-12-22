"""Run: python -m pytest ml/test_features.py   (no MediaPipe needed)"""
import json
from pathlib import Path

import pytest

from features import feature_names, head_pose, load_spec, rotation, rotation_from_flat, window_features

HERE = Path(__file__).parent
FIX = json.loads((HERE / "parity_fixture.json").read_text(encoding="utf-8"))
SPEC = load_spec()


def _frames():
    out = []
    for f in FIX["frames"]:
        if f is None:
            out.append(None)
            continue
        shapes = {c["categoryName"]: c["score"] for c in f["blendshapes"] if c["categoryName"] in SPEC["blendshapes"]}
        out.append({"blendshapes": shapes, "pose": head_pose(rotation(f["matrix_rows"]))})
    return out


def test_fixture_matches_spec():
    assert FIX["spec_version"] == SPEC["version"]
    assert FIX["feature_names"] == feature_names(SPEC)


def test_angles_recovered():
    """The formulas in the spec invert R = Rz(roll) Ry(yaw) Rx(pitch)."""
    for f in FIX["frames"]:
        if f:
            pose = head_pose(rotation(f["matrix_rows"]))
            for k, v in f["angles"].items():
                assert pose[k] == pytest.approx(v, abs=1e-9)


def test_flat_layouts_agree():
    f = next(x for x in FIX["frames"] if x)
    m = f["matrix_rows"]
    col = [m[r][c] for c in range(4) for r in range(4)]
    row = [m[r][c] for r in range(4) for c in range(4)]
    assert rotation_from_flat(col, "column_major") == rotation(m) == rotation_from_flat(row, "row_major")


def test_window_features():
    face_ratio, feats = window_features(_frames(), SPEC)
    assert face_ratio == pytest.approx(FIX["expected"]["face_ratio"])
    assert feats == pytest.approx(FIX["expected"]["features"], abs=1e-9)
    assert len(feats) == len(feature_names(SPEC))


def test_too_few_faces():
    frames = _frames()[:5] + [None] * 20
    face_ratio, feats = window_features(frames, SPEC)
    assert feats is None and 0 < face_ratio < 1
    assert window_features([], SPEC) == (0.0, None)
