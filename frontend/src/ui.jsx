import { useEffect, useState } from "react";
import { go } from "./lib/router.js";

export function ErrorBox({ error }) {
  if (!error) return null;
  return <div className="notice error" role="alert">{error.message || String(error)}</div>;
}

export function Loading({ text = "Loading..." }) {
  return <p className="muted" aria-live="polite">{text}</p>;
}

// Runs an async action with a busy flag and an error message.
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  async function run(fn) {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e);
      return undefined;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, setError, run };
}

// Tutor text: `code` spans rendered as code, everything else as plain text (no HTML).
export function RichText({ text }) {
  const parts = String(text || "").split(/(`[^`\n]+`)/g);
  return parts.map((p, i) =>
    p.startsWith("`") && p.endsWith("`") && p.length > 2 ? <code key={i}>{p.slice(1, -1)}</code> : <span key={i}>{p}</span>
  );
}

export function formatDate(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString(undefined, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
}

export function Redirect({ to }) {
  useEffect(() => { go(to); }, [to]);
  return null;
}
