import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Fonts are bundled and served from this site, so participants' browsers contact no font CDN.
import "@fontsource-variable/geist";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/jetbrains-mono";
import App from "./App.jsx";
// Styles in cascade order (imported here rather than with CSS @import, which the dev server resolved wrongly).
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import "./styles/learner.css";
import "./styles/workspace.css";
import "./styles/admin.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>
);
