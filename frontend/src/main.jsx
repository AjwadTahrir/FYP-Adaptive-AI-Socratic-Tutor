import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Fonts are bundled and served from this site, so participants' browsers contact no font CDN.
import "@fontsource-variable/geist";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/jetbrains-mono";
import App from "./App.jsx";
import "./styles/index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>
);
