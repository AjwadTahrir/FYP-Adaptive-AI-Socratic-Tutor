// Dev-only page (#/dev/webcam, not in production builds): shows your camera with the face
// mesh drawn on it, and everything the study's webcam pipeline computes from it, live.
// It runs exactly the study's steps (same fps, 10-second windows, features and trained
// model) but posts nothing to the backend. Participants never see their video: during the
// study the frames go into MediaPipe and are dropped (see webcam.js).
import { useEffect, useRef, useState } from "react";
import spec from "../../../ml/feature_spec.json";
import { frameFromResult, predict, windowFeatures } from "./features.js";
import { loadClassifier } from "./webcam.js";

const BASE = import.meta.env.BASE_URL;
const WASM_URL = import.meta.env.VITE_MEDIAPIPE_WASM || `${BASE}mediapipe/wasm`;
const FACE_MODEL_URL = import.meta.env.VITE_FACE_MODEL_URL || `${BASE}mediapipe/face_landmarker.task`;
const WINDOW_MS = spec.window_seconds * 1000;

const pct = (x) => (x == null ? "–" : `${Math.round(x * 100)}%`);
const deg = (x) => `${x >= 0 ? "+" : ""}${x.toFixed(1)}°`;

export default function WebcamMonitor() {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const run = useRef(null);                       // { stream, landmarker, timers, frames, windowStart }
  const [state, setState] = useState("off");      // off | starting | on | error
  const [error, setError] = useState(null);
  const [model, setModel] = useState(null);
  const [frame, setFrame] = useState(null);       // latest processed frame (or null = no face)
  const [win, setWin] = useState({ elapsed: 0, frames: 0, faces: 0 });
  const [windows, setWindows] = useState([]);     // finished windows, newest first

  useEffect(() => () => stop(), []);              // release the camera when leaving the page

  async function start() {
    setError(null); setState("starting"); setWindows([]); setFrame(null);
    try {
      const loaded = await loadClassifier();
      if (!loaded.model) throw new Error(`Model not usable: ${loaded.reason}`);
      setModel(loaded.model);
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" }, audio: false });
      const video = videoRef.current;
      video.srcObject = stream;
      await video.play();
      const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
      const fileset = await FilesetResolver.forVisionTasks(WASM_URL);
      const landmarker = await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: FACE_MODEL_URL, delegate: "GPU" }, runningMode: "VIDEO", numFaces: 1,
        outputFaceBlendshapes: true, outputFacialTransformationMatrixes: true });
      const r = { stream, landmarker, frames: [], windowStart: Date.now() };
      r.frameTimer = setInterval(() => grab(r, loaded.model), Math.round(1000 / spec.fps));
      r.tick = setInterval(() => setWin((w) => ({ ...w, elapsed: Date.now() - r.windowStart })), 200);
      run.current = r;
      setState("on");
    } catch (e) {
      stop();
      setError(e.message || String(e));
      setState("error");
    }
  }

  function grab(r, m) {
    const video = videoRef.current;
    if (!video || video.readyState < 2) return;
    const result = r.landmarker.detectForVideo(video, performance.now());
    const f = frameFromResult(result, spec);
    r.frames.push(f);
    setFrame(f);
    draw(result.faceLandmarks?.[0]);
    if (Date.now() - r.windowStart >= WINDOW_MS) flush(r, m);   // same 10 s windows as the study
    const faces = r.frames.filter(Boolean).length;
    setWin({ elapsed: Date.now() - r.windowStart, frames: r.frames.length, faces });
  }

  function flush(r, m) {
    const frames = r.frames;
    const start = r.windowStart;
    r.frames = []; r.windowStart = Date.now();
    const { faceRatio, features } = windowFeatures(frames, spec);
    setWindows((ws) => [{
      start, end: r.windowStart, faceRatio, enoughFace: !!features,
      confusion: features ? predict(m, "confusion", features) : null,
      disengaged: features ? predict(m, "disengaged", features) : null,
    }, ...ws].slice(0, 12));
  }

  function draw(points) {
    const canvas = canvasRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!points) return;
    ctx.fillStyle = "rgba(120, 220, 170, 0.85)";
    for (const p of points) ctx.fillRect(p.x * canvas.width - 1, p.y * canvas.height - 1, 2, 2);
  }

  function stop() {
    const r = run.current;
    run.current = null;
    if (r) {
      clearInterval(r.frameTimer); clearInterval(r.tick);
      r.landmarker?.close();
      r.stream?.getTracks().forEach((t) => t.stop());
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    draw(null);
    setState((s) => (s === "error" ? s : "off"));
  }

  const last = windows[0];
  const shapes = frame ? spec.blendshapes.map((b) => [b, frame.blendshapes[b] ?? 0]) : [];

  return (
    <div className="page"><div className="container stack">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div>
          <h1>Webcam monitor (dev only)</h1>
          <p className="small muted">Same pipeline as the study: {spec.fps} frames/s, {spec.window_seconds}-second windows, the trained model. Nothing is sent to the server.</p>
        </div>
        {state === "on"
          ? <button className="btn" onClick={stop}>Stop camera</button>
          : <button className="btn btn-primary" onClick={start} disabled={state === "starting"}>
              {state === "starting" ? "Starting..." : "Start camera"}</button>}
      </div>
      {error && <div className="notice error">{error}</div>}

      <div className="wm-grid">
        <div className="panel wm-video-panel">
          <div className="wm-video">
            <video ref={videoRef} muted playsInline />
            <canvas ref={canvasRef} />
            {state !== "on" && <div className="wm-placeholder">{state === "starting" ? "Starting the camera..." : "Camera off"}</div>}
            {state === "on" && (
              <span className={`wm-badge ${frame ? "ok" : "bad"}`}>{frame ? "Face found" : "No face"}</span>
            )}
          </div>
          <div className="panel-body stack-sm">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>Current window</strong>
              <span className="small muted">{Math.min(spec.window_seconds, win.elapsed / 1000).toFixed(1)} / {spec.window_seconds} s · {win.faces}/{win.frames} frames with a face (needs {spec.min_face_frames})</span>
            </div>
            <div className="wm-bar"><span style={{ width: `${Math.min(100, (100 * win.elapsed) / WINDOW_MS)}%` }} /></div>
          </div>
        </div>

        <div className="stack">
          <div className="panel"><div className="panel-body stack-sm">
            <strong>Last window: what the tutor receives</strong>
            {!last ? <p className="small muted">The first result appears {spec.window_seconds} seconds after the camera starts.</p> : (
              <>
                <Meter label="Confusion (signal c, policy weight ≤ 0.1)" value={last.confusion} />
                <Meter label="Disengagement (logged only)" value={last.disengaged} />
                <p className="small muted">Face in {pct(last.faceRatio)} of frames.{!last.enoughFace && " Too few face frames: no probabilities are sent for this window."}</p>
                <p className="small muted">For reference, on DAiSEE test clips the model averaged {pct(model?.evaluation?.confusion?.test?.mean_predicted)} confusion and {pct(model?.evaluation?.disengaged?.test?.mean_predicted)} disengagement.</p>
              </>
            )}
          </div></div>

          <div className="panel"><div className="panel-body stack-sm">
            <strong>This frame</strong>
            {!frame ? <p className="small muted">{state === "on" ? "No face in view." : "Start the camera."}</p> : (
              <>
                <div className="row small">
                  <span>Pitch {deg(frame.pose.pitch)}</span><span>Yaw {deg(frame.pose.yaw)}</span><span>Roll {deg(frame.pose.roll)}</span>
                </div>
                <div className="wm-shapes">
                  {shapes.map(([name, v]) => (
                    <div key={name} className="wm-shape">
                      <span className="mono">{name}</span>
                      <div className="wm-bar thin"><span style={{ width: `${v * 100}%` }} /></div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div></div>
        </div>
      </div>

      {windows.length > 0 && (
        <div className="panel"><div className="table-wrap">
          <table className="table">
            <thead><tr><th scope="col">Window</th><th scope="col" className="num">Confusion</th><th scope="col" className="num">Disengagement</th><th scope="col" className="num">Face frames</th></tr></thead>
            <tbody>
              {windows.map((w) => (
                <tr key={w.start}>
                  <td>{new Date(w.start).toLocaleTimeString()}–{new Date(w.end).toLocaleTimeString()}</td>
                  <td className="num">{pct(w.confusion)}</td><td className="num">{pct(w.disengaged)}</td><td className="num">{pct(w.faceRatio)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div></div>
      )}

      <style>{`
        .wm-grid { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: var(--s-4); align-items: start; }
        @media (max-width: 860px) { .wm-grid { grid-template-columns: 1fr; } }
        .wm-video-panel { overflow: hidden; }
        .wm-video { position: relative; aspect-ratio: 4 / 3; background: #111; }
        .wm-video video, .wm-video canvas { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; transform: scaleX(-1); }
        .wm-placeholder { position: absolute; inset: 0; display: grid; place-items: center; color: #bbb; font-size: var(--text-sm); }
        .wm-badge { position: absolute; top: 12px; left: 12px; padding: 4px 10px; border-radius: 999px; font-size: var(--text-xs); font-weight: 600; }
        .wm-badge.ok { background: var(--success-bg); color: var(--success); }
        .wm-badge.bad { background: var(--error-bg); color: var(--error); }
        .wm-bar { height: 8px; border-radius: 999px; background: var(--rule); overflow: hidden; }
        .wm-bar.thin { height: 5px; }
        .wm-bar > span { display: block; height: 100%; background: var(--sage); transition: width var(--t-fast) var(--ease); }
        .wm-meter-value { font-size: var(--text-xl); font-weight: 600; font-variant-numeric: tabular-nums; }
        .wm-shapes { display: grid; grid-template-columns: 1fr 1fr; gap: 4px var(--s-4); }
        .wm-shape { display: grid; grid-template-columns: 1fr 70px; gap: 8px; align-items: center; font-size: var(--text-xs); }
        .wm-shape .mono { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      `}</style>
    </div></div>
  );
}

function Meter({ label, value }) {
  return (
    <div className="stack-sm">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <span className="small">{label}</span><span className="wm-meter-value">{pct(value)}</span>
      </div>
      <div className="wm-bar"><span style={{ width: `${(value ?? 0) * 100}%` }} /></div>
    </div>
  );
}
