"""Extract webcam features from DAiSEE, one row per 10-second clip.

    ml/.venv/Scripts/python ml/extract_daisee.py C:/path/to/DAiSEE [--workers 12] [--limit N]

Each DAiSEE clip is 10 seconds, the same length as one browser window, so each clip
becomes exactly one training example. Frames are sampled at spec["fps"] (5 fps) and
run through the same MediaPipe Face Landmarker (VIDEO mode, one face, blendshapes and
transformation matrix) the browser uses, then reduced with ml/features.window_features.

Output: ml/data/daisee_features.csv (git-ignored). The run is resumable: clips already
in the CSV are skipped, so it can be stopped and restarted.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
from features import feature_names, frame_from_result, load_spec  # noqa: E402

DEFAULT_MODEL = ML.parent / "frontend" / "public" / "mediapipe" / "face_landmarker.task"
OUT = ML / "data" / "daisee_features.csv"
SPLITS = {"Train": "TrainLabels.csv", "Validation": "ValidationLabels.csv", "Test": "TestLabels.csv"}


def find_root(path: Path) -> Path:
    """Accept either the folder that holds DataSet/ and Labels/, or its parent."""
    for p in (path, path / "DAiSEE"):
        if (p / "DataSet").is_dir() and (p / "Labels").is_dir():
            return p
    raise SystemExit(f"could not find DataSet/ and Labels/ under {path}")


def list_clips(root: Path) -> list[dict]:
    clips = []
    for split, label_file in SPLITS.items():
        videos = {p.stem: p for p in (root / "DataSet" / split).rglob("*") if p.suffix.lower() in (".avi", ".mp4")}
        with open(root / "Labels" / label_file, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row = {k.strip(): v.strip() for k, v in row.items()}
                stem = Path(row["ClipID"]).stem
                if stem not in videos:
                    continue                      # label for a clip removed in data cleaning
                clips.append({"clip": stem, "split": split, "subject": videos[stem].parent.parent.name,
                              "path": str(videos[stem]),
                              "boredom": int(row["Boredom"]), "engagement": int(row["Engagement"]),
                              "confusion": int(row["Confusion"]), "frustration": int(row["Frustration"])})
    return clips


_landmarker_opts = None


def _init(model_path: str) -> None:
    global _landmarker_opts
    os.environ.setdefault("GLOG_minloglevel", "2")
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import FaceLandmarkerOptions, RunningMode
    _landmarker_opts = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model_path), running_mode=RunningMode.VIDEO, num_faces=1,
        output_face_blendshapes=True, output_facial_transformation_matrixes=True)


def process(clip: dict) -> dict:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python.vision import FaceLandmarker
    from features import window_features

    spec = load_spec()
    step_ms = 1000.0 / spec["fps"]
    end_ms = spec["window_seconds"] * 1000.0
    cap = cv2.VideoCapture(clip["path"])
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames, idx, next_ms = [], 0, 0.0
    with FaceLandmarker.create_from_options(_landmarker_opts) as lm:
        while next_ms < end_ms:
            ok, bgr = cap.read()
            if not ok:
                break
            t_ms = idx * 1000.0 / fps
            idx += 1
            if t_ms + 1e-6 < next_ms:
                continue
            next_ms += step_ms
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            result = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(t_ms))
            frames.append(frame_from_result(result, spec))
    cap.release()
    face_ratio, feats = window_features(frames, spec)
    out = {k: v for k, v in clip.items() if k != "path"}
    out.update(n_frames=len(frames), face_ratio=face_ratio, has_features=int(feats is not None))
    for name, v in zip(feature_names(spec), feats or [None] * len(feature_names(spec))):
        out[f"f_{name}"] = v
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("daisee")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit", type=int, default=0, help="only process this many new clips (for a quick test)")
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    args = ap.parse_args()

    spec = load_spec()
    clips = list_clips(find_root(Path(args.daisee)))
    OUT.parent.mkdir(exist_ok=True)
    header = ["clip", "split", "subject", "boredom", "engagement", "confusion", "frustration",
              "n_frames", "face_ratio", "has_features", "spec_version"] + [f"f_{n}" for n in feature_names(spec)]
    done = set()
    if OUT.exists():
        with open(OUT, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if rows and rows[0].get("spec_version") != str(spec["version"]):
            raise SystemExit(f"{OUT} was made with another feature spec version; delete it and rerun")
        done = {r["clip"] for r in rows}
    todo = [c for c in clips if c["clip"] not in done]
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(clips)} labelled clips, {len(done)} already done, {len(todo)} to process, {args.workers} workers",
          flush=True)

    new_file = not OUT.exists()
    t0 = time.time()
    with open(OUT, "a", newline="", encoding="utf-8") as f, \
            ProcessPoolExecutor(args.workers, initializer=_init, initargs=(args.model,)) as pool:
        w = csv.DictWriter(f, fieldnames=header)
        if new_file:
            w.writeheader()
        futures = {pool.submit(process, c): c for c in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                row = fut.result()
            except Exception as e:                # one bad video must not stop the run
                print(f"failed {futures[fut]['clip']}: {e}", flush=True)
                continue
            row["spec_version"] = spec["version"]
            w.writerow(row)
            if i % 100 == 0 or i == len(todo):
                f.flush()
                rate = i / (time.time() - t0)
                print(f"{i}/{len(todo)}  {rate:.1f} clips/s  ~{(len(todo) - i) / rate / 60:.0f} min left", flush=True)


if __name__ == "__main__":
    main()
