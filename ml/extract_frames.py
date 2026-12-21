"""Save MediaPipe's raw per-frame output for every DAiSEE clip, for feature experiments.

    ml/.venv/Scripts/python ml/extract_frames.py C:/path/to/DAiSEE [--workers 12]

Unlike ml/extract_daisee.py (which saves only the current spec's window features), this keeps
every sampled frame: all 52 blendshapes and the head pose, so new window features can be tried
in seconds without reading the 15 GB of video again. Sampling is the same as the study
(spec fps, first window_seconds of each clip, VIDEO mode, one face).

Output: ml/data/frames/<clip>.npz (git-ignored), each with
  values   float32 [n_frames, 3 + 52]: pitch, yaw, roll, then the blendshapes; NaN when no face
  face     bool    [n_frames]
plus ml/data/frames/_meta.json with the column names. Resumable: existing clips are skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
from extract_daisee import DEFAULT_MODEL, find_root, list_clips  # noqa: E402
from features import head_pose, load_spec, rotation  # noqa: E402

OUT = ML / "data" / "frames"
_opts = None


def _init(model_path: str) -> None:
    global _opts
    os.environ.setdefault("GLOG_minloglevel", "2")
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import FaceLandmarkerOptions, RunningMode
    _opts = FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model_path), running_mode=RunningMode.VIDEO,
                                  num_faces=1, output_face_blendshapes=True, output_facial_transformation_matrixes=True)


def process(clip: dict):
    import cv2
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks.python.vision import FaceLandmarker

    spec = load_spec()
    step_ms, end_ms = 1000.0 / spec["fps"], spec["window_seconds"] * 1000.0
    cap = cv2.VideoCapture(clip["path"])
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    rows, faces, names = [], [], None
    idx, next_ms = 0, 0.0
    with FaceLandmarker.create_from_options(_opts) as lm:
        while next_ms < end_ms:
            ok, bgr = cap.read()
            if not ok:
                break
            t_ms = idx * 1000.0 / fps
            idx += 1
            if t_ms + 1e-6 < next_ms:
                continue
            next_ms += step_ms
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,
                                               data=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), int(t_ms))
            if res.face_blendshapes and res.facial_transformation_matrixes:
                cats = res.face_blendshapes[0]
                names = [c.category_name for c in cats]
                pose = head_pose(rotation(res.facial_transformation_matrixes[0]))
                rows.append([pose["pitch"], pose["yaw"], pose["roll"]] + [c.score for c in cats])
                faces.append(True)
            else:
                rows.append(None)
                faces.append(False)
    cap.release()
    width = 3 + (len(names) if names else 52)
    values = np.full((len(rows), width), np.nan, dtype=np.float32)
    for i, r in enumerate(rows):
        if r is not None:
            values[i] = r
    np.savez_compressed(OUT / f"{clip['clip']}.npz", values=values, face=np.array(faces, dtype=bool))
    return clip["clip"], names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("daisee")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    clips = list_clips(find_root(Path(args.daisee)))
    todo = [c for c in clips if not (OUT / f"{c['clip']}.npz").exists()]
    meta_path = OUT / "_meta.json"
    print(f"{len(clips)} clips, {len(clips) - len(todo)} done, {len(todo)} to process", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(args.workers, initializer=_init, initargs=(args.model,)) as pool:
        futures = {pool.submit(process, c): c for c in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                _, names = fut.result()
            except Exception as e:  # noqa: BLE001
                print(f"failed {futures[fut]['clip']}: {e}", flush=True)
                continue
            if names and not meta_path.exists():
                meta_path.write_text(json.dumps({"columns": ["pitch", "yaw", "roll"] + names,
                                                 "fps": load_spec()["fps"]}, indent=1), encoding="utf-8")
            if i % 200 == 0 or i == len(todo):
                rate = i / (time.time() - t0)
                print(f"{i}/{len(todo)}  {rate:.1f} clips/s  ~{(len(todo) - i) / rate / 60:.0f} min left", flush=True)


if __name__ == "__main__":
    main()
