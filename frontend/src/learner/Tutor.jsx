// Tutoring session (screen 6). The interface is identical in all three conditions:
// only the backend policy differs. Each turn sends client timestamps for when the
// tutor message was shown and when the learner submitted (response-time signal).
import { useEffect, useRef, useState } from "react";
import { CameraOff, ChevronDown, Clock, Lightbulb, SkipForward, Video, CircleStop } from "lucide-react";
import { Button, Confirm, ErrorBox, Loading, RichText, Ticks, useAction } from "../ui.jsx";
import { useWebcam } from "../webcam/useWebcam.js";

export default function Tutor({ api, onDone }) {
  const [session, setSession] = useState(null);
  const [problem, setProblem] = useState(null);
  const [messages, setMessages] = useState([]);
  const [pattern, setPattern] = useState("");
  const [explanation, setExplanation] = useState("");
  const [checkinDue, setCheckinDue] = useState(false);
  const [over, setOver] = useState(null);           // null | "completed" | "time_up" | "ended"
  const [webcamOn, setWebcamOn] = useState(false);
  const [confirm, setConfirm] = useState(null);     // null | "skip" | "end"
  const shownAt = useRef(Date.now());
  const chatEnd = useRef(null);
  const patternInput = useRef(null);
  const started = useRef(false);      // StrictMode runs effects twice in dev: start the session once
  const inFlight = useRef(false);     // a double click or Ctrl+Enter twice must not send two turns
  const start = useAction();
  const act = useAction();

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    start.run(async () => {
      const s = await api.startSession();
      setSession(s);
      setProblem(s.problem);
      setWebcamOn(s.webcam_enabled);
      // after a reload the conversation so far comes back from the server
      const history = (s.history || []).map(({ attempt, ...m }) => (attempt ? { ...m, pattern: attempt } : m));
      setMessages(history.length ? history : s.tutor_message ? [{ role: "tutor", text: s.tutor_message }] : []);
      setCheckinDue(Boolean(s.checkin_due));
      if (s.session_over) setOver("ended");
      shownAt.current = Date.now();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api]);

  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, checkinDue, act.busy]);

  const wide = useMediaQuery("(min-width: 1024px)");
  const camera = useWebcam({ api, sessionId: session?.session_id, enabled: webcamOn, active: !over });
  const remaining = useCountdown(session?.ends_at);
  useEffect(() => {
    if (session && remaining === 0 && !over) {
      api.endSession(session.session_id).catch(() => {});
      setOver("time_up");
    }
  }, [remaining, session, over, api]);

  async function send(body, learnerBubble) {
    if (inFlight.current || over) return false;
    inFlight.current = true;
    const submittedAt = Date.now();
    if (learnerBubble) setMessages((m) => [...m, learnerBubble]);
    const res = await act.run(() => api.turn(session.session_id,
      { ...body, client_shown_at: shownAt.current, client_submitted_at: submittedAt }));
    inFlight.current = false;
    if (!res) {
      if (learnerBubble) setMessages((m) => m.slice(0, -1));
      return false;
    }
    setMessages((m) => {
      const next = [...m];
      if (learnerBubble && res.feedback) next[next.length - 1] = { ...learnerBubble, feedback: res.feedback };
      if (res.tutor_message) next.push({ role: "tutor", text: res.tutor_message });
      if (res.problem && problem && res.problem.problem_id !== problem.problem_id)
        next.push({ role: "system", text: `Problem ${res.problem.position} of ${res.problem.total}: ${res.problem.title}` });
      return next;
    });
    if (res.problem) setProblem(res.problem);
    setCheckinDue(res.checkin_due);
    if (res.session_over) setOver(res.end_reason || "ended");
    shownAt.current = Date.now();
    return true;
  }

  async function submitAnswer(e) {
    e?.preventDefault();
    const p = pattern.trim();
    const text = explanation.trim();
    if (!p && !text) return;
    const ok = p
      ? await send({ kind: "attempt", pattern: p, explanation: text || null }, { role: "learner", pattern: p, text })
      : await send({ kind: "reply", message: text }, { role: "learner", text });
    if (ok) { setPattern(""); setExplanation(""); patternInput.current?.focus(); }
  }

  const hint = () => send({ kind: "hint" }, { role: "learner", text: "Can I have a hint?" });
  const checkin = (value) => {
    setCheckinDue(false);
    send({ kind: "checkin", checkin: value }, { role: "learner", text: value === "stuck" ? "I'm stuck." : "I'm fine, thanks." });
  };
  const skip = () => { setConfirm(null); send({ kind: "skip" }, { role: "learner", text: "Next problem, please." }); };
  async function endEarly() {
    setConfirm(null);
    await act.run(() => api.endSession(session.session_id));
    setOver("ended");
  }
  async function webcamOff() {
    setWebcamOn(false);                       // the camera stops now, whatever the server says
    await act.run(() => api.webcamOff(session.session_id));
  }

  if (start.error) {
    return (
      <div className="page"><div className="measure stack">
        <ErrorBox error={start.error} title="The session could not start" />
        <div><Button onClick={() => window.location.reload()}>Try again</Button></div>
      </div></div>
    );
  }
  if (!session) return <div className="page"><div className="measure"><Loading text="Starting your session..." /></div></div>;

  const busy = act.busy;
  const canSend = !busy && Boolean(pattern.trim() || explanation.trim());
  const lowTime = remaining !== null && remaining <= 120;

  const sessionInfo = (
    <div className="ws-session">
      <div className={`ws-timer ${lowTime ? "is-low" : ""}`}>
        <Clock aria-hidden="true" />
        <span className="tabular" role="timer" aria-label={remaining !== null ? `${fmt(remaining)} left` : "Time left"}>
          {remaining !== null ? fmt(remaining) : "--:--"}</span>
        <span className="muted small">left</span>
      </div>
      <WebcamStatus webcamOn={webcamOn} camera={camera} onOff={webcamOff} />
    </div>
  );

  return (
    <div className="workspace">
      <aside className="ws-problem" aria-label="Current problem">
        <ProblemCard collapsible={!wide} summary={
          <span className="ws-count">
            {problem ? <>Problem {problem.position} <span className="muted">of {problem.total}</span></> : "Problems"}
          </span>
        }>
          {problem && <ProblemSteps position={problem.position} total={problem.total} done={over === "completed"} />}
          {problem ? (
            <div className="ws-problem-body">
              <h1 className="ws-title">{problem.title}</h1>
              {problem.topic && <p className="ws-topic">{capitalise(problem.topic)}</p>}
              <p className="ws-prompt">{problem.prompt}</p>
              <p className="ws-note">
                Patterns use Python <code>re</code> syntax and are tested with <code>re.search</code>.
              </p>
            </div>
          ) : <p className="ws-problem-body muted">No more problems.</p>}
        </ProblemCard>

        <div className="ws-aside-foot">
          {sessionInfo}
          {!over && (
            <div className="ws-end">
              {confirm === "end" ? (
                <Confirm text="End the session now?" confirmLabel="Yes, end" onConfirm={endEarly} onCancel={() => setConfirm(null)} danger />
              ) : (
                <Button variant="ghost" size="sm" icon={CircleStop} onClick={() => setConfirm("end")} disabled={busy}>End session</Button>
              )}
            </div>
          )}
        </div>
      </aside>

      <section className="ws-convo" aria-label="Conversation with the tutor">
        <div className="ws-transcript">
          <ol className="transcript" aria-live="polite" aria-relevant="additions">
            {messages.map((m, i) => <Entry key={i} m={m} />)}
            {busy && (
              <li className="entry entry-tutor is-writing">
                <div className="entry-who"><span className="who-mark" aria-hidden="true" />Tutor</div>
                <div className="writing" role="status"><span /><span /><span /><span className="sr-only">The tutor is writing...</span></div>
              </li>
            )}
            {checkinDue && !over && !busy && (
              <li className="checkin">
                <span className="checkin-q">Quick check: how is it going?</span>
                <span className="row-tight">
                  <Button size="sm" onClick={() => checkin("stuck")}>I'm stuck</Button>
                  <Button size="sm" onClick={() => checkin("fine")}>I'm fine</Button>
                </span>
              </li>
            )}
          </ol>
          <div ref={chatEnd} />
        </div>

        <div className="ws-dock">
          <div className="ws-dock-inner">
            <ErrorBox error={act.error} />
            {over ? (
              <div className="ws-over">
                <div>
                  <h2 className="section-title">
                    {over === "completed" ? "You have finished all the problems. Well done!"
                      : over === "time_up" ? "Time is up for the tutoring session. Thank you!"
                      : "The tutoring session has ended."}
                  </h2>
                </div>
                <Button variant="primary" onClick={onDone}>Continue to the next test</Button>
              </div>
            ) : (
              <form className="composer" onSubmit={submitAnswer}
                    onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submitAnswer(e); }}>
                <div className="composer-fields">
                  <label className="composer-pattern">
                    <span className="composer-label">Your pattern</span>
                    <input ref={patternInput} type="text" className="input code" value={pattern} onChange={(e) => setPattern(e.target.value)}
                           placeholder="e.g. [a-z]+" autoComplete="off" autoCapitalize="off" spellCheck={false} disabled={busy} />
                  </label>
                  <label className="composer-text">
                    <span className="composer-label">Explain your reasoning, or reply to the tutor</span>
                    <textarea className="textarea" value={explanation} onChange={(e) => setExplanation(e.target.value)} rows={1}
                              placeholder="Why does your pattern work? What does each part do?" disabled={busy} />
                  </label>
                </div>
                <div className="composer-actions">
                  <Button icon={Lightbulb} onClick={hint} disabled={busy}>Hint</Button>
                  {confirm === "skip" ? (
                    <Confirm text="Skip this problem?" confirmLabel="Yes, next problem" onConfirm={skip} onCancel={() => setConfirm(null)} />
                  ) : (
                    <Button variant="ghost" icon={SkipForward} onClick={() => setConfirm("skip")} disabled={busy}>Next problem</Button>
                  )}
                  <span className="spacer" />
                  <span className="composer-kbd small muted" aria-hidden="true"><kbd>Ctrl</kbd> <kbd>Enter</kbd> sends</span>
                  <Button type="submit" variant="primary" disabled={!canSend} busy={busy} busyText="Sending">
                    {pattern.trim() ? "Check my pattern" : "Send"}
                  </Button>
                </div>
              </form>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

// The fixed texts of the learner's button actions (the same texts the server returns in the history).
const ACTION_TEXTS = new Set(["Can I have a hint?", "Next problem, please.", "I'm stuck.", "I'm fine, thanks."]);

function Entry({ m }) {
  if (m.role === "system") {
    return <li className="entry-divider"><span>{m.text}</span></li>;
  }
  if (m.role === "tutor") {
    return (
      <li className="entry entry-tutor">
        <div className="entry-who"><span className="who-mark" aria-hidden="true" />Tutor</div>
        <div className="entry-text"><RichText text={m.text} /></div>
      </li>
    );
  }
  if (!m.pattern && ACTION_TEXTS.has(m.text)) {
    // hints, skips and check-ins: a quiet note rather than a full message
    return (
      <li className="entry entry-learner is-action">
        <div className="entry-who">You</div>
        <div className="entry-action">{m.text}</div>
      </li>
    );
  }
  const f = m.feedback;
  const pass = f && f.valid && f.passed === f.total;
  return (
    <li className="entry entry-learner">
      <div className="entry-who">You</div>
      <div className="entry-card">
        {m.pattern && (
          <div className="specimen">
            <code className="specimen-pattern">{m.pattern}</code>
            {f && (
              <span className={`specimen-result ${pass ? "is-pass" : f.valid ? "is-partial" : "is-invalid"}`}>
                {f.valid && <Ticks passed={f.passed} total={f.total} />}
                <span>{f.text}</span>
              </span>
            )}
          </div>
        )}
        {m.text && <div className="entry-text">{m.text}</div>}
      </div>
    </li>
  );
}

// On narrow screens the problem folds away under its summary line; on wide ones it is always shown.
function ProblemCard({ collapsible, summary, children }) {
  if (!collapsible) {
    return <div className="ws-problem-card"><div className="ws-summary">{summary}</div>{children}</div>;
  }
  return (
    <details className="ws-problem-card" open>
      <summary>{summary}<ChevronDown className="ws-chevron" aria-hidden="true" /></summary>
      {children}
    </details>
  );
}

function useMediaQuery(query) {
  const get = () => (typeof window !== "undefined" && window.matchMedia ? window.matchMedia(query).matches : true);
  const [matches, setMatches] = useState(get);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const on = () => setMatches(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [query]);
  return matches;
}

function ProblemSteps({ position, total, done }) {
  if (!total) return null;
  return (
    <div className="steps ws-steps" aria-hidden="true">
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={i + 1 < position || done ? "done" : i + 1 === position ? "now" : ""} />
      ))}
    </div>
  );
}

function WebcamStatus({ webcamOn, camera, onOff }) {
  if (webcamOn && (camera === "on" || camera === "starting")) {
    return (
      <div className="ws-webcam">
        <span className="status-dot live" aria-hidden="true" />
        <Video aria-hidden="true" />
        <span className="ws-webcam-text">
          {camera === "on" ? "Webcam on (video stays in your browser)" : "Starting the webcam..."}
        </span>
        <button type="button" className="link-btn" onClick={onOff}>Turn off</button>
      </div>
    );
  }
  return (
    <div className="ws-webcam is-off">
      <CameraOff aria-hidden="true" />
      <span className="ws-webcam-text">
        {camera === "error" ? "Webcam unavailable: the session continues without it"
          : camera === "not_used" ? "Webcam not in use" : "Webcam off"}
      </span>
    </div>
  );
}

function useCountdown(endsAt) {
  const [left, setLeft] = useState(null);
  useEffect(() => {
    if (!endsAt) return undefined;
    const end = new Date(endsAt).getTime();
    const tick = () => setLeft(Math.max(0, Math.round((end - Date.now()) / 1000)));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [endsAt]);
  return left;
}

function fmt(s) {
  const m = Math.floor(s / 60);
  return `${m}:${String(s % 60).padStart(2, "0")}`;
}

function capitalise(s) {
  return s ? s[0].toUpperCase() + s.slice(1) : s;
}
