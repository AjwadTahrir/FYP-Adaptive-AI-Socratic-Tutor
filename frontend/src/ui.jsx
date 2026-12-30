// Klass shared components. Screens compose these; styling lives in src/styles/.
import { useEffect, useId, useRef, useState } from "react";
import { AlertCircle, Check as CheckMark, CheckCircle2, Copy, Eye, EyeOff, Info, TriangleAlert } from "lucide-react";
import { go } from "./lib/router.js";

// ------------------------------------------------------------------ async helper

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

// ------------------------------------------------------------------ buttons

export function Spinner({ label }) {
  return <span className="spinner" role={label ? "status" : undefined} aria-label={label} aria-hidden={label ? undefined : true} />;
}

/** variant: primary | secondary | ghost | danger. `busy` shows a spinner and the busyText. */
export function Button({ variant = "secondary", size, block, icon: Icon, busy, busyText, children, className = "", ...rest }) {
  const cls = ["btn", variant !== "secondary" && `btn-${variant}`, size === "sm" && "btn-sm", block && "btn-block", className]
    .filter(Boolean).join(" ");
  return (
    <button type="button" className={cls} aria-busy={busy || undefined} {...rest}>
      {busy ? <Spinner /> : Icon && <Icon aria-hidden="true" />}
      {busy && busyText ? busyText : children}
    </button>
  );
}

// ------------------------------------------------------------------ feedback

const NOTICE_ICON = { info: Info, success: CheckCircle2, warning: TriangleAlert, error: AlertCircle, neutral: Info };

export function Notice({ tone = "info", title, children, role, className = "" }) {
  const Icon = NOTICE_ICON[tone] || Info;
  return (
    <div className={`notice ${tone} ${className}`} role={role}>
      <Icon aria-hidden="true" />
      <div className="notice-body">
        {title && <strong>{title}</strong>}
        {title && children ? <div>{children}</div> : children}
      </div>
    </div>
  );
}

export function ErrorBox({ error, title }) {
  if (!error) return null;
  return <Notice tone="error" role="alert" title={title}>{error.message || String(error)}</Notice>;
}

export function Loading({ text = "Loading" }) {
  return <div className="loading" role="status"><Dots />{text}</div>;
}

export function Tag({ tone, icon: Icon, children }) {
  return <span className={`tag ${tone || ""}`}>{Icon && <Icon aria-hidden="true" />}{children}</span>;
}

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="empty">
      {Icon && <Icon aria-hidden="true" />}
      {title && <strong>{title}</strong>}
      {children && <div className="small">{children}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ forms

/** A labelled control. `children` gets the control; id and aria wiring are passed through render props. */
export function Field({ label, hint, error, tag, children, className = "" }) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const describedBy = [hintId, errId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={`field ${className}`}>
      <label className="field-label" htmlFor={id}>{label}{tag && <span className="field-tag">{tag}</span>}</label>
      {typeof children === "function" ? children({ id, "aria-describedby": describedBy, "aria-invalid": error ? true : undefined }) : children}
      {hint && <div className="field-hint" id={hintId}>{hint}</div>}
      {error && <div className="field-error" id={errId}><AlertCircle aria-hidden="true" />{error}</div>}
    </div>
  );
}

/** A radio or checkbox drawn as a selectable row. */
export function Option({ type = "radio", label, sub, className = "", ...input }) {
  return (
    <label className={`option ${className}`}>
      <input type={type} className="check" {...input} />
      <span>{label}{sub && <span className="option-sub">{sub}</span>}</span>
    </label>
  );
}

export function Check({ label, className = "", ...input }) {
  return (
    <label className={`choice ${className}`}>
      <input type="checkbox" className="check" {...input} />
      <span>{label}</span>
    </label>
  );
}

/** Two-step confirmation in place of a browser dialog. */
export function Confirm({ text, confirmLabel, onConfirm, onCancel, danger, busy }) {
  return (
    <span className={`confirm ${danger ? "danger" : ""}`} role="group" aria-label={text}>
      <span>{text}</span>
      <Button size="sm" variant={danger ? "danger" : "primary"} onClick={onConfirm} disabled={busy} busy={busy}>{confirmLabel}</Button>
      <Button size="sm" variant="ghost" onClick={onCancel}>Cancel</Button>
    </span>
  );
}

// ------------------------------------------------------------------ layout

export function PageHead({ overline, title, lead, children }) {
  return (
    <header className="page-head">
      <div>
        {overline && <span className="overline">{overline}</span>}
        <h1>{title}</h1>
        {lead && <p className="lead">{lead}</p>}
      </div>
      {children && <div className="row">{children}</div>}
    </header>
  );
}

/** Three dots while something loads. */
export function Dots() {
  return <span className="dots" aria-hidden="true"><i /><i /><i /></span>;
}

export function Wordmark({ href, sub }) {
  return (
    <a className="wordmark" href={href} aria-label={sub ? `Klass, ${sub}` : "Klass home"}>
      <img src="/klass.svg" alt="" width="94" height="28" />
      {sub && <span className="wordmark-sub" aria-hidden="true">{sub}</span>}
    </a>
  );
}

// ------------------------------------------------------------------ study specifics

/** One mark per hidden test string, filled for each that passes. */
export function Ticks({ passed, total }) {
  if (!total) return null;
  const marks = Array.from({ length: total }, (_, i) => i < passed);
  return (
    <span className="ticks" aria-hidden="true">
      {marks.map((on, i) => <i key={i} className={on ? "pass" : ""} />)}
    </span>
  );
}

function useCopy(text) {
  const [copied, setCopied] = useState(false);
  useEffect(() => { if (!copied) return undefined; const t = setTimeout(() => setCopied(false), 2000); return () => clearTimeout(t); }, [copied]);
  const copy = async () => { try { await navigator.clipboard.writeText(text); setCopied(true); } catch { /* clipboard blocked: the code can be shown */ } };
  return [copied, copy];
}

export function CodeDisplay({ code }) {
  const [copied, copy] = useCopy(code);
  return (
    <div className="code-display">
      <span className="code" aria-label={`Participant code ${code.split("").join(" ")}`}>{code}</span>
      <Button size="sm" variant="ghost" icon={copied ? CheckMark : Copy} onClick={copy} aria-live="polite">
        {copied ? "Copied" : "Copy"}
      </Button>
    </div>
  );
}

/** The participant code, hidden until the learner asks: it opens their work, so it should not sit on a shared screen. */
export function MaskedCode({ code }) {
  const [shown, setShown] = useState(false);
  const [copied, copy] = useCopy(code);
  return (
    <div className="masked">
      <span className="masked-code" aria-live="polite">{shown ? code : <><span aria-hidden="true">{"\u2022".repeat(code.length)}</span><span className="sr-only">hidden</span></>}</span>
      <Button size="sm" icon={shown ? EyeOff : Eye} onClick={() => setShown(!shown)}>{shown ? "Hide code" : "Show code"}</Button>
      <Button size="sm" icon={copied ? CheckMark : Copy} onClick={copy}>{copied ? "Copied" : "Copy code"}</Button>
    </div>
  );
}

/** A button that opens a small panel. Escape, a click elsewhere or following a link closes it. */
export function Menu({ label, icon: Icon, children }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null), btn = useRef(null);
  const id = useId();
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const left = () => setOpen(false);
    document.addEventListener("pointerdown", away); document.addEventListener("keydown", esc); window.addEventListener("hashchange", left);
    return () => { document.removeEventListener("pointerdown", away); document.removeEventListener("keydown", esc); window.removeEventListener("hashchange", left); };
  }, [open]);
  return (
    <div className="menu" ref={box}>
      <button type="button" ref={btn} className="btn btn-ghost btn-sm" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
        {Icon && <Icon aria-hidden="true" />}{label}</button>
      {open && <div className="menu-panel" id={id} role="group" aria-label={label}>{children}</div>}
    </div>
  );
}

// Tutor text: `code` spans rendered as code, everything else as plain text (no HTML).
export function RichText({ text }) {
  const parts = String(text || "").split(/(`[^`\n]+`)/g);
  return (
    <span className="richtext">
      {parts.map((p, i) =>
        p.startsWith("`") && p.endsWith("`") && p.length > 2 ? <code key={i}>{p.slice(1, -1)}</code> : <span key={i}>{p}</span>
      )}
    </span>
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

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
/** "four skills", "one skill"; `start` for the start of a sentence. */
export function count(n, noun, start) {
  const text = `${NUMBERS[n] ?? n} ${noun}${n === 1 ? "" : "s"}`;
  return start ? text[0].toUpperCase() + text.slice(1) : text;
}
