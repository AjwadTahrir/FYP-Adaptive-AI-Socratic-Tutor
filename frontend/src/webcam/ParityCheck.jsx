// Dev-only page (#/dev/parity, not in production builds): runs the face landmarker on
// one image you pick, in this browser, and compares head pose and blendshapes with the
// output of `python ml/parity_image.py <same image>`. See ml/check_parity.md.
import { useState } from "react";
import spec from "../../../ml/feature_spec.json";
import { detectLayout, frameFromResult } from "./features.js";

const BASE = import.meta.env.BASE_URL;
const WASM_URL = import.meta.env.VITE_MEDIAPIPE_WASM || `${BASE}mediapipe/wasm`;
const FACE_MODEL_URL = import.meta.env.VITE_FACE_MODEL_URL || `${BASE}mediapipe/face_landmarker.task`;

export default function ParityCheck() {
  const [js, setJs] = useState(null);
  const [py, setPy] = useState("");
  const [error, setError] = useState(null);

  async function run(file) {
    setError(null); setJs(null);
    try {
      const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
      const fileset = await FilesetResolver.forVisionTasks(WASM_URL);
      const lm = await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: FACE_MODEL_URL, delegate: "CPU" }, runningMode: "IMAGE", numFaces: 1,
        outputFaceBlendshapes: true, outputFacialTransformationMatrixes: true,
      });
      const bitmap = await createImageBitmap(file);
      const result = lm.detect(bitmap);
      lm.close();
      const frame = frameFromResult(result, spec);
      if (!frame) throw new Error("no face found in this image");
      const data = result.facialTransformationMatrixes[0].data;
      setJs({ matrix_flat: Array.from(data), detected_layout: detectLayout(data),
              spec_layout: spec.head_pose.matrix_layout_js, pose: frame.pose, blendshapes: frame.blendshapes });
    } catch (e) {
      setError(e.message || String(e));
    }
  }

  let comparison = null;
  if (js && py.trim()) {
    try {
      const p = JSON.parse(py);
      const rows = [
        ...["pitch", "yaw", "roll"].map((k) => [k, js.pose[k], p.pose[k], 1.0]),
        ...spec.blendshapes.map((b) => [b, js.blendshapes[b] ?? 0, p.blendshapes[b] ?? 0, 0.02]),
      ].map(([name, a, b, tol]) => ({ name, a, b, diff: Math.abs(a - b), ok: Math.abs(a - b) <= tol }));
      comparison = { rows, ok: rows.every((r) => r.ok) };
    } catch (e) {
      comparison = { parseError: e.message };
    }
  }

  return (
    <div className="page"><div className="container">
      <div className="panel"><div className="panel-body stack">
        <h1>Webcam parity check (dev only)</h1>
        <p className="small muted">
          The image is processed in this browser only. Run <code>python ml/parity_image.py your.jpg</code> on the same
          image and paste its output below. Pose should agree within 1°, blendshapes within 0.02.
        </p>
        <label className="field"><span className="field-label">Image with one face</span>
          <input type="file" accept="image/*" onChange={(e) => e.target.files[0] && run(e.target.files[0])} /></label>
        {error && <div className="notice error">{error}</div>}
        {js && (
          <>
            <p>Detected matrix layout: <strong>{js.detected_layout || "unclear"}</strong> (spec: {js.spec_layout})
              {js.detected_layout && js.detected_layout !== js.spec_layout && <span className="notice warning"> Mismatch: fix matrix_layout_js in ml/feature_spec.json.</span>}</p>
            <details><summary>Browser output (JSON)</summary><pre className="mono small">{JSON.stringify(js, null, 1)}</pre></details>
          </>
        )}
        <label className="field"><span className="field-label">Python output (paste)</span>
          <textarea className="textarea code" rows={5} value={py} onChange={(e) => setPy(e.target.value)} /></label>
        {comparison?.parseError && <div className="notice error">Could not read the Python output: {comparison.parseError}</div>}
        {comparison?.rows && (
          <>
            <div className={`notice ${comparison.ok ? "success" : "error"}`}>
              {comparison.ok ? "Browser and Python agree." : "Browser and Python differ: see the rows marked ✗."}
            </div>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th scope="col">Value</th><th scope="col" className="num">Browser</th><th scope="col" className="num">Python</th>
                  <th scope="col" className="num">Difference</th><th scope="col">OK</th></tr></thead>
                <tbody>
                  {comparison.rows.map((r) => (
                    <tr key={r.name}><td>{r.name}</td><td className="num">{r.a.toFixed(4)}</td><td className="num">{r.b.toFixed(4)}</td>
                      <td className="num">{r.diff.toFixed(4)}</td><td>{r.ok ? "✓" : "✗"}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div></div>
    </div></div>
  );
}
