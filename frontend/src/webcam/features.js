// Webcam features and the logistic regression, as pure functions (no camera, no
// DOM) so they can be tested in Node and matched against ml/features.py.
// The spec (ml/feature_spec.json) is passed in rather than imported, for the same reason.

const DEG = 180 / Math.PI;

export function featureNames(spec) {
  const names = [];
  for (const b of spec.blendshapes) for (const s of spec.blendshape_stats) names.push(`${b}_${s}`);
  for (const a of spec.head_pose.angles) for (const s of spec.head_pose.stats) names.push(`${a}_${s}`);
  names.push("face_ratio");
  return names;
}

// R[row][col] from MediaPipe's flat 4x4 matrix.
export function rotationFromFlat(data, layout) {
  const at = layout === "row_major" ? (r, c) => data[r * 4 + c] : (r, c) => data[c * 4 + r];
  return [0, 1, 2].map((r) => [0, 1, 2].map((c) => at(r, c)));
}

// The translation z (distance from the camera, large and negative) tells the layout apart:
// index 14 when column-major, index 11 when row-major. Returns null if unclear.
export function detectLayout(data) {
  const colZ = data[14];
  const rowZ = data[11];
  if (colZ < -1 && Math.abs(rowZ) < 1e-6) return "column_major";
  if (rowZ < -1 && Math.abs(colZ) < 1e-6) return "row_major";
  return null;
}

export function headPose(R) {
  const clip = (x) => Math.max(-1, Math.min(1, x));
  return {
    pitch: Math.atan2(R[2][1], R[2][2]) * DEG,
    yaw: Math.asin(clip(-R[2][0])) * DEG,
    roll: Math.atan2(R[1][0], R[0][0]) * DEG,
  };
}

// One processed frame -> { blendshapes: {name: score}, pose: {pitch, yaw, roll} }, or null when no face.
export function frameFromResult(result, spec) {
  const cats = result?.faceBlendshapes?.[0]?.categories;
  const matrix = result?.facialTransformationMatrixes?.[0];
  if (!cats || !matrix) return null;
  const wanted = new Set(spec.blendshapes);
  const blendshapes = {};
  for (const c of cats) if (wanted.has(c.categoryName)) blendshapes[c.categoryName] = c.score;
  return { blendshapes, pose: headPose(rotationFromFlat(matrix.data, spec.head_pose.matrix_layout_js)) };
}

function stats(xs) {
  const n = xs.length;
  const mean = xs.reduce((a, b) => a + b, 0) / n;
  const std = Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / n);   // population std
  const absmean = xs.reduce((a, b) => a + Math.abs(b), 0) / n;
  return { mean, std, absmean };
}

// frames: one entry per processed frame in the window (null = no face).
// Returns { faceRatio, features } where features is null if too few frames had a face.
export function windowFeatures(frames, spec) {
  const faces = frames.filter(Boolean);
  const faceRatio = frames.length ? faces.length / frames.length : 0;
  if (faces.length < spec.min_face_frames) return { faceRatio, features: null };
  const out = [];
  for (const b of spec.blendshapes) {
    const s = stats(faces.map((f) => f.blendshapes[b] ?? 0));
    for (const k of spec.blendshape_stats) out.push(s[k]);
  }
  for (const a of spec.head_pose.angles) {
    const s = stats(faces.map((f) => f.pose[a]));
    for (const k of spec.head_pose.stats) out.push(s[k]);
  }
  out.push(faceRatio);
  return { faceRatio, features: out };
}

// A model is usable only if it is trained on this spec version with exactly these features.
export function checkModel(model, spec) {
  if (!model || model.status !== "trained") return "the webcam model is not trained yet";
  if (model.feature_spec_version !== spec.version) return "the webcam model was trained on another feature spec version";
  const names = featureNames(spec);
  if (JSON.stringify(model.feature_names) !== JSON.stringify(names)) return "the webcam model's features do not match the spec";
  const n = names.length;
  if (model.mean?.length !== n || model.std?.length !== n) return "the webcam model's scaler has the wrong length";
  for (const key of ["confusion", "disengaged"]) {
    const m = model.models?.[key];
    if (m && (m.coef?.length !== n || typeof m.intercept !== "number")) return `the ${key} model is malformed`;
  }
  if (!model.models?.confusion) return "the webcam model has no confusion classifier";
  return null;
}

export function predict(model, key, x) {
  const m = model.models[key];
  if (!m) return null;
  let z = m.intercept;
  for (let i = 0; i < x.length; i++) {
    const sd = model.std[i] || 1;
    z += m.coef[i] * ((x[i] - model.mean[i]) / sd);
  }
  return 1 / (1 + Math.exp(-z));
}
