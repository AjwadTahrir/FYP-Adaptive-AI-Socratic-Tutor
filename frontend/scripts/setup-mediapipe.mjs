// Puts the MediaPipe files the webcam module needs into public/mediapipe/, so the
// study site serves them itself and participants' browsers never contact a CDN.
//   node scripts/setup-mediapipe.mjs           copy the WASM runtime from node_modules
//   node scripts/setup-mediapipe.mjs --model   also download face_landmarker.task (about 3.6 MB) if missing
import { cpSync, existsSync, mkdirSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(root, "public", "mediapipe");
const MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

mkdirSync(out, { recursive: true });
cpSync(join(root, "node_modules", "@mediapipe", "tasks-vision", "wasm"), join(out, "wasm"), { recursive: true });
console.log("mediapipe: WASM runtime copied to public/mediapipe/wasm");

const modelPath = join(out, "face_landmarker.task");
if (existsSync(modelPath)) {
  console.log(`mediapipe: face_landmarker.task present (${(statSync(modelPath).size / 1e6).toFixed(1)} MB)`);
} else if (process.argv.includes("--model")) {
  console.log(`mediapipe: downloading ${MODEL_URL}`);
  const res = await fetch(MODEL_URL);
  if (!res.ok) throw new Error(`download failed: HTTP ${res.status}`);
  writeFileSync(modelPath, Buffer.from(await res.arrayBuffer()));
  console.log(`mediapipe: saved face_landmarker.task (${(statSync(modelPath).size / 1e6).toFixed(1)} MB)`);
} else {
  console.log("mediapipe: face_landmarker.task missing; run `npm run setup:mediapipe` to download it");
}
