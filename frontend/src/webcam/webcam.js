// Browser-only confusion estimate. Frames go from the camera into MediaPipe in this
// tab and are dropped straight away: nothing is drawn, stored or uploaded. Every
// window_seconds the features are reduced to two probabilities (and the share of
// frames with a face), and only those numbers are passed to onWindow.
import spec from "../../../ml/feature_spec.json";
import { checkModel, detectLayout, frameFromResult, predict, windowFeatures } from "./features.js";

const BASE = import.meta.env.BASE_URL;
const WASM_URL = import.meta.env.VITE_MEDIAPIPE_WASM || `${BASE}mediapipe/wasm`;
const FACE_MODEL_URL = import.meta.env.VITE_FACE_MODEL_URL || `${BASE}mediapipe/face_landmarker.task`;
const CLASSIFIER_URL = `${BASE}webcam_model.json`;

// Fetch and check the classifier. Returns { model } or { reason } when it must not be used.
export async function loadClassifier() {
  let model;
  try {
    const res = await fetch(CLASSIFIER_URL, { cache: "no-store" });
    if (!res.ok) return { reason: "the webcam model file is missing" };
    model = await res.json();
  } catch {
    return { reason: "the webcam model file could not be read" };
  }
  const reason = checkModel(model, spec);
  return reason ? { reason } : { model };
}

export class WebcamEstimator {
  constructor({ model, onWindow, onError }) {
    this.model = model;
    this.onWindow = onWindow;
    this.onError = onError;
    this.stopped = false;
    this.frames = [];
    this.layoutWarned = false;
  }

  async start() {
    const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
    if (this.stopped) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" }, audio: false,
    });
    if (this.stopped) { this.release(); return; }
    // A video element that is never attached to the page: it only feeds MediaPipe.
    this.video = document.createElement("video");
    this.video.muted = true;
    this.video.playsInline = true;
    this.video.srcObject = this.stream;
    await this.video.play();

    const fileset = await FilesetResolver.forVisionTasks(WASM_URL);
    this.landmarker = await FaceLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: FACE_MODEL_URL, delegate: "GPU" },
      runningMode: "VIDEO",
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    });
    if (this.stopped) { this.release(); return; }

    this.windowStart = Date.now();
    this.frameTimer = setInterval(() => this.grab(), Math.round(1000 / spec.fps));
    this.windowTimer = setInterval(() => this.flush(), spec.window_seconds * 1000);
  }

  grab() {
    if (!this.landmarker || this.video.readyState < 2) return;
    try {
      const result = this.landmarker.detectForVideo(this.video, performance.now());
      const m = result.facialTransformationMatrixes?.[0];
      if (m && !this.layoutWarned) {
        const found = detectLayout(m.data);
        if (found && found !== spec.head_pose.matrix_layout_js) {
          this.layoutWarned = true;
          console.warn(`[webcam] matrix looks ${found}, spec says ${spec.head_pose.matrix_layout_js}: see ml/check_parity.md`);
        }
      }
      this.frames.push(frameFromResult(result, spec));
    } catch (e) {
      this.fail(e);
    }
  }

  flush() {
    const frames = this.frames;
    const start = this.windowStart;
    this.frames = [];
    this.windowStart = Date.now();
    if (!frames.length) return;
    const { faceRatio, features } = windowFeatures(frames, spec);
    const round = (x) => (x == null ? null : Math.round(x * 10000) / 10000);
    this.onWindow({
      window_start: start,
      window_end: this.windowStart,
      confusion_prob: features ? round(predict(this.model, "confusion", features)) : null,
      disengaged_prob: features ? round(predict(this.model, "disengaged", features)) : null,
      face_ratio: round(faceRatio),
    });
  }

  fail(e) {
    if (this.stopped) return;
    this.stop();
    this.onError?.(e);
  }

  release() {
    clearInterval(this.frameTimer);
    clearInterval(this.windowTimer);
    this.stream?.getTracks().forEach((t) => t.stop());     // the camera light goes off here
    if (this.video) this.video.srcObject = null;
    this.landmarker?.close();
    this.landmarker = null;
    this.stream = null;
  }

  stop() {
    this.stopped = true;
    this.frames = [];
    this.release();
  }
}
