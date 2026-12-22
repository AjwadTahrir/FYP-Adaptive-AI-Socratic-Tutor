// Run: npm test   (Node's built-in runner; no camera or browser needed)
// Checks the JS features against ml/parity_fixture.json, which ml/features.py also checks.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { checkModel, detectLayout, featureNames, frameFromResult, predict, windowFeatures } from "./features.js";

const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf-8"));
const SPEC = read("../../../ml/feature_spec.json");
const FIX = read("../../../ml/parity_fixture.json");

// What MediaPipe JS hands us: blendshape categories and a flat column-major 4x4 matrix.
const colMajor = (m) => [0, 1, 2, 3].flatMap((c) => [0, 1, 2, 3].map((r) => m[r][c]));
const results = FIX.frames.map((f) => (f === null ? {} : {
  faceBlendshapes: [{ categories: f.blendshapes }],
  facialTransformationMatrixes: [{ rows: 4, columns: 4, data: colMajor(f.matrix_rows) }],
}));

const close = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol, `${a} vs ${b}`);

test("feature names match the fixture (same order as Python)", () => {
  assert.deepEqual(featureNames(SPEC), FIX.feature_names);
});

test("head angles are recovered from the matrix", () => {
  FIX.frames.forEach((f, i) => {
    if (!f) return;
    const frame = frameFromResult(results[i], SPEC);
    for (const k of ["pitch", "yaw", "roll"]) close(frame.pose[k], f.angles[k]);
  });
});

test("window features equal the Python ones", () => {
  const { faceRatio, features } = windowFeatures(results.map((r) => frameFromResult(r, SPEC)), SPEC);
  close(faceRatio, FIX.expected.face_ratio);
  assert.equal(features.length, FIX.expected.features.length);
  features.forEach((v, i) => close(v, FIX.expected.features[i]));
});

test("layout detection finds column-major", () => {
  const data = results.find((r) => r.facialTransformationMatrixes).facialTransformationMatrixes[0].data;
  assert.equal(detectLayout(data), "column_major");
  const m = FIX.frames.find(Boolean).matrix_rows;
  assert.equal(detectLayout(m.flat()), "row_major");
});

test("too few face frames gives no features", () => {
  const frames = [...results.slice(0, 5), ...Array(20).fill({})].map((r) => frameFromResult(r, SPEC));
  const out = windowFeatures(frames, SPEC);
  assert.equal(out.features, null);
  assert.ok(out.faceRatio > 0 && out.faceRatio < 1);
});

test("model checks and prediction", () => {
  const names = featureNames(SPEC);
  const n = names.length;
  // The shipped model (ml/train_classifier.py) must match the current spec.
  assert.equal(checkModel(read("../../public/webcam_model.json"), SPEC), null);
  assert.match(checkModel({ status: "untrained" }, SPEC), /not trained/);
  const model = {
    status: "trained", feature_spec_version: SPEC.version, feature_names: names,
    mean: Array(n).fill(0), std: Array(n).fill(1),
    models: { confusion: { coef: Array(n).fill(0), intercept: 0 }, disengaged: { coef: Array(n).fill(0), intercept: 2 } },
  };
  assert.equal(checkModel(model, SPEC), null);
  close(predict(model, "confusion", Array(n).fill(3)), 0.5);
  close(predict(model, "disengaged", Array(n).fill(3)), 1 / (1 + Math.exp(-2)));
  assert.match(checkModel({ ...model, feature_spec_version: 99 }, SPEC), /another feature spec/);
  assert.match(checkModel({ ...model, feature_names: names.slice(1) }, SPEC), /do not match/);
  assert.match(checkModel({ ...model, models: { confusion: { coef: [1], intercept: 0 } } }, SPEC), /malformed/);
});
