import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // The webcam code imports ../ml/feature_spec.json (shared with the Python side).
    // Allow only that folder outside the frontend, so the dev server never serves backend files.
    fs: { allow: [".", "../ml"] },
  },
});
