// Tutoring session (screen 6). The interface is identical in all three conditions:
// only the backend policy differs. Each turn sends client timestamps for when the
// tutor message was shown and when the learner submitted (response-time signal).
import { useEffect, useRef, useState } from "react";
import { ErrorBox, Loading, RichText, useAction } from "../ui.jsx";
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

  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, checkinDue]);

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
    if (ok) { setPattern(""); setExplanation(""); }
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

  if (start.error) return <div className="page"><ErrorBox error={start.error} /><button onClick={() => window.location.reload()}>Try again</button></div>;
  if (!session) return <div className="page"><Loading text="Starting your session..." /></div>;

  return (
    <div className="page wide">
      <div className="tutor-grid">
        <aside className="card problem-panel" aria-label="Current problem">
          <div className="row small muted">
            {problem && <span>Problem {problem.position} of {problem.total}</span>}
            <span className="spacer" />
            {remaining !== null && <span className="timer" aria-label="Time left">{fmt(remaining)} left</span>}
          </div>
          {problem ? (
            <>
              <h1 style={{ marginTop: 8 }}>{problem.title}</h1>
              <p className="prompt">{problem.prompt}</p>
              <p className="small muted">Patterns use Python <code>re</code> syntax and are tested with <code>re.search</code>.</p>
            </>
          ) : <p>No more problems.</p>}
          <div className="small" style={{ marginTop: 16 }}>
            {webcamOn && (camera === "on" || camera === "starting") ? (
              <div className="row">
                <span><span className="dot" aria-hidden="true" />
                  {camera === "on" ? "Webcam on (video stays in your browser)" : "Starting the webcam..."}</span>
                <button className="link" onClick={webcamOff}>Turn off</button>
              </div>
            ) : (
              <span className="muted"><span className="dot off" aria-hidden="true" />
                {camera === "error" ? "Webcam unavailable: the session continues without it"
                  : camera === "not_used" ? "Webcam not in use" : "Webcam off"}</span>
            )}
          </div>
        </aside>

        <section className="card" aria-label="Conversation with the tutor">
          <div className="chat" aria-live="polite">
            {messages.map((m, i) => <Bubble key={i} m={m} />)}
            {act.busy && <div className="bubble system">The tutor is writing...</div>}
            {checkinDue && !over && !act.busy && (
              <div className="notice info checkin">
                <span>Quick check: how is it going?</span>
                <button onClick={() => checkin("stuck")}>I'm stuck</button>
                <button onClick={() => checkin("fine")}>I'm fine</button>
              </div>
            )}
            <div ref={chatEnd} />
          </div>

          <ErrorBox error={act.error} />

          {over ? (
            <div className="notice ok" style={{ marginTop: 12 }}>
              <p style={{ marginBottom: 8 }}>
                {over === "completed" ? "You have finished all the problems. Well done!"
                  : over === "time_up" ? "Time is up for the tutoring session. Thank you!"
                  : "The tutoring session has ended."}
              </p>
              <button className="primary" onClick={onDone}>Continue to the next test</button>
            </div>
          ) : (
            <form className="composer" onSubmit={submitAnswer}
                  onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submitAnswer(e); }}>
              <label className="field">
                <span>Your pattern</span>
                <input type="text" className="mono" value={pattern} onChange={(e) => setPattern(e.target.value)}
                       placeholder="e.g. [a-z]+" autoComplete="off" spellCheck={false} disabled={act.busy} />
              </label>
              <label className="field">
                <span>Explain your reasoning, or reply to the tutor</span>
                <textarea value={explanation} onChange={(e) => setExplanation(e.target.value)} rows={2}
                          placeholder="Why does your pattern work? What does each part do?" disabled={act.busy} />
              </label>
              <div className="row">
                <button className="primary" disabled={act.busy || (!pattern.trim() && !explanation.trim())}>
                  {pattern.trim() ? "Check my pattern" : "Send"}
                </button>
                <button type="button" onClick={hint} disabled={act.busy}>Hint</button>
                <span className="spacer" />
                {confirm === "skip" ? (
                  <span className="row small">Skip this problem?
                    <button type="button" onClick={skip}>Yes, next problem</button>
                    <button type="button" onClick={() => setConfirm(null)}>No</button></span>
                ) : confirm === "end" ? (
                  <span className="row small">End the session now?
                    <button type="button" onClick={endEarly}>Yes, end</button>
                    <button type="button" onClick={() => setConfirm(null)}>No</button></span>
                ) : (
                  <>
                    <button type="button" onClick={() => setConfirm("skip")} disabled={act.busy}>Next problem</button>
                    <button type="button" className="link small" onClick={() => setConfirm("end")}>End session</button>
                  </>
                )}
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>Tip: Ctrl+Enter sends.</p>
            </form>
          )}
        </section>
      </div>
    </div>
  );
}

function Bubble({ m }) {
  if (m.role === "system") return <div className="bubble system">{m.text}</div>;
  if (m.role === "tutor") return <div className="bubble tutor"><RichText text={m.text} /></div>;
  return (
    <div className="bubble learner">
      {m.pattern && <div><span className="pattern">{m.pattern}</span></div>}
      {m.text && <div>{m.text}</div>}
      {m.feedback && (
        <div className={`feedback ${m.feedback.valid && m.feedback.passed === m.feedback.total ? "pass" : "fail"}`}>
          {m.feedback.text}
        </div>
      )}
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
