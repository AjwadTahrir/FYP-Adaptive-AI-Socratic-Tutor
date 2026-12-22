"""Writes ml/parity_fixture.json: synthetic frames with known head angles, and the
features ml/features.py computes for them. The frontend test checks that JS gets
the same numbers. Rerun only when the spec changes."""
import json
import math
import random

from features import feature_names, head_pose, load_spec, rotation, window_features


def rot(pitch, yaw, roll):
    """R = Rz(roll) @ Ry(yaw) @ Rx(pitch), angles in degrees (the convention in the spec)."""
    p, y, r = (math.radians(v) for v in (pitch, yaw, roll))
    rx = [[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]]
    ry = [[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]]
    rz = [[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]]
    mul = lambda a, b: [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mul(rz, mul(ry, rx))


def main():
    spec = load_spec()
    rng = random.Random(7)
    frames_in, frames = [], []
    for i in range(15):
        if i in (3, 8, 12):                                   # no face in these frames
            frames_in.append(None)
            frames.append(None)
            continue
        angles = {"pitch": rng.uniform(-25, 25), "yaw": rng.uniform(-40, 40), "roll": rng.uniform(-15, 15)}
        R = rot(**angles)
        m = [R[0] + [rng.uniform(-3, 3)], R[1] + [rng.uniform(-3, 3)], R[2] + [-45 + rng.uniform(-5, 5)], [0, 0, 0, 1]]
        cats = [{"categoryName": b, "score": round(rng.random(), 4)} for b in spec["blendshapes"]]
        cats.append({"categoryName": "_neutral", "score": 0.5})            # ignored: not in the spec
        frames_in.append({"blendshapes": cats, "matrix_rows": m, "angles": angles})
        frames.append({"blendshapes": {c["categoryName"]: c["score"] for c in cats if c["categoryName"] in spec["blendshapes"]},
                       "pose": head_pose(rotation(m))})
    face_ratio, feats = window_features(frames, spec)
    out = {"spec_version": spec["version"], "feature_names": feature_names(spec), "frames": frames_in,
           "expected": {"face_ratio": face_ratio, "features": feats}}
    with open("parity_fixture.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"wrote parity_fixture.json: {len(feats)} features, face_ratio {face_ratio:.3f}")


if __name__ == "__main__":
    main()
