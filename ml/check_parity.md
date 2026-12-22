# Webcam parity check: browser vs Python

The classifier is trained in Python (`ml/`) and used in the browser (`frontend/src/webcam/`).
Both must compute **exactly the same features**, or the model sees different inputs at study
time than in training. Two checks cover this.

## 1. The maths (automatic, no camera)

Both implementations compute the window features for the same synthetic frames
(`ml/parity_fixture.json`, with known head angles) and must match to 1e-9:

```
python -m pytest ml/test_features.py        # Python side
cd frontend && npm test                     # JS side
```

If you change `ml/feature_spec.json`, change `ml/features.py` and `frontend/src/webcam/features.js`
together, bump `version` in the spec, run `python ml/make_fixture.py`, then both tests.

## 2. The matrix layout (once, on a real image)

MediaPipe returns the 4x4 facial transformation matrix as a numpy 4x4 array in Python but as a
**flat list of 16 numbers** in JavaScript. Read in the wrong order, the head angles come out wrong
(the rotation is transposed) while everything still "works". The spec says the JS array is
column-major (`head_pose.matrix_layout_js`); this check confirms it on a real face.

1. Install once:
   ```
   cd frontend && npm run setup:mediapipe        # copies the WASM runtime, downloads face_landmarker.task
   pip install -r ml/requirements.txt
   ```
2. Take a photo of one face with the head **clearly turned and tilted** (if the head is straight,
   a transposed rotation looks almost the same and the check proves little).
3. Python: `python ml/parity_image.py photo.jpg` and copy the JSON it prints.
4. Browser: `cd frontend && npm run dev`, open http://localhost:5173/#/dev/parity
   (dev builds only), choose the same photo, paste the Python JSON.
5. The page shows the layout it detected and compares pitch/yaw/roll (within 1°) and the
   blendshapes (within 0.02). Expected result: "Detected matrix layout: column_major" and
   "Browser and Python agree".

If the page reports a different layout, set `matrix_layout_js` in `ml/feature_spec.json` to what it
detected, bump the spec `version`, regenerate the fixture, and retrain. During the study the browser
also checks the layout of each frame and logs one console warning if it disagrees with the spec.

**Record the result for the report:** date, MediaPipe version (1.2.3 on both sides), detected
layout, and the largest pose and blendshape differences.

| Date | MediaPipe | Detected layout | Max pose diff (°) | Max blendshape diff | Result |
|------|-----------|-----------------|-------------------|---------------------|--------|
| 2026-12-21 | 1.2.3 | column_major | 0.18 | 0.007 | Agree. Image: DAiSEE Test clip 8264120269, frame 190 (head turned >= 13 deg on all three axes); browser: Edge 159, headless |

## 3. End to end with a camera feed (2026-12-21)

Edge (headless) with a DAiSEE Test clip as a fake camera (`--use-file-for-fake-video-capture`), a
participant with webcam consent, on the tutoring screen: the camera turned on, a window was posted
every 10 s with confusion and disengagement probabilities and face ratio (0.97 to 0.98), both were
stored in `webcam_windows`, and the next turn's signal had `webcam_conf` = the mean of the
overlapping windows (0.4391), with the webcam share of S capped at 0.1 (S = 0.1939).
