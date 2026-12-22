"""Prints what MediaPipe Python sees in one image, for the browser parity check.

    python ml/parity_image.py face.jpg [--model path/to/face_landmarker.task]

Paste the printed JSON into the dev page http://localhost:5173/#/dev/parity after
choosing the same image there. See ml/check_parity.md.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

from features import frame_from_result, load_spec

DEFAULT_MODEL = Path(__file__).parent.parent / "frontend" / "public" / "mediapipe" / "face_landmarker.task"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    args = ap.parse_args()
    spec = load_spec()
    opts = FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=args.model),
                                 running_mode=RunningMode.IMAGE, num_faces=1,
                                 output_face_blendshapes=True, output_facial_transformation_matrixes=True)
    with FaceLandmarker.create_from_options(opts) as lm:
        result = lm.detect(mp.Image.create_from_file(args.image))
    frame = frame_from_result(result, spec)
    if frame is None:
        raise SystemExit("no face found in this image")
    m = result.facial_transformation_matrixes[0]
    print(json.dumps({"mediapipe": mp.__version__, "matrix_rows": [[round(float(v), 6) for v in row] for row in m],
                      "pose": frame["pose"], "blendshapes": frame["blendshapes"]}, indent=1))


if __name__ == "__main__":
    main()
