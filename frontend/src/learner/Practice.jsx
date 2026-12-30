// The practice workspace. The problem and the learner's pattern take the page; the tutor writes in the margin.
import { useCallback, useEffect, useRef, useState } from "react";
import { CircleHelp, CornerDownLeft, Lightbulb, MessageCircleQuestion, TextQuote } from "lucide-react";
import { replyKind, splitReply } from "../lib/reply.js";
import { Examples, MarkedPattern, PatternEditor, SkillSign } from "../regex-ui.jsx";
import { Button, Confirm, ErrorBox, Dots, Loading, RichText, Ticks, useAction } from "../ui.jsx";
import CheckQuestion from "./CheckQuestion.jsx";
import Finished from "./Finished.jsx";

const NAMES = { classes: "Character classes", quantifiers: "Quantifiers", anchors: "Anchors", groups: "Groups and alternation" };
const ASKED = { hint: "Asked for a hint", stuck: "Said you were stuck", fine: "Said you were fine" };

export default function Practice({ api, skill, onDone }) {
  const [sess, setSess] = useState(null);
  const [carried, setCarried] = useState(null);        // the tutor's last words when the problem changes
  const load = useAction();
  const shownAt = useRef(Date.now());
  const show = useCallback((s) => { setSess(s); shownAt.current = Date.now(); }, []);
  const open = useCallback(() => load.run(async () => show(await api.startSession(skill))), [api, skill, show]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { open(); }, [open]);

  if (load.error) {
    return (
      <div className="page"><div className="measure stack"><ErrorBox error={load.error} />
        <div className="row"><Button onClick={open}>Try again</Button><a className="btn" href="#/learn">Back to the skill map</a></div>
      </div></div>
    );
  }
  if (!sess) return <div className="page"><div className="measure"><Loading text="Setting out the problem" /></div></div>;
  if (sess.phase === "check" && !sess.session_over) {
    return <CheckQuestion api={api} sessionId={sess.session_id} onContinue={() => { setCarried(null); return open(); }} onFinished={() => setSess({ ...sess, session_over: true })} />;
  }
  if (sess.session_over) return <Finished api={api} skill={skill} solved={sess.problems_solved} total={sess.problem.total} onDone={onDone} />;
  return (
    <Workspace key={sess.problem.problem_id} api={api} sess={sess} carried={carried} shownAt={shownAt}
               onResult={(s) => { setCarried(s.problem?.problem_id !== sess.problem.problem_id ? s.tutor_message : null); show(s); }} />
  );
}

function Workspace({ api, sess, carried, shownAt, onResult }) {
  const { problem, items } = sess;
  const attempts = items.filter((t) => t.kind === "attempt");
  const last = attempts[attempts.length - 1];
  const replies = items.filter((t) => t.role === "tutor");
  const note = replies[replies.length - 1];
  const mark = note?.annotation;
  const [pattern, setPattern] = useState(last?.pattern || "");
  const [why, setWhy] = useState("");
  const [answer, setAnswer] = useState("");
  const [pending, setPending] = useState(null);
  const [ending, setEnding] = useState(false);
  const { busy, error, run } = useAction();
  const editor = useRef(null);
  const reply = useRef(null);
  const result = useRef(null);
  const mounted = useRef(false);

  useEffect(() => { editor.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => {
    if (!mounted.current) { mounted.current = true; return; }
    if (sess.solved) reply.current?.focus({ preventScroll: true });
    if (window.innerWidth < 960) result.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [items.length, sess.solved]);

  async function send(kind, body = {}) {
    if (busy) return;
    setPending(kind);
    const out = await run(() => api.turn(sess.session_id, { kind, ...body, client_shown_at: shownAt.current, client_submitted_at: Date.now() }));
    if (out) {
      if (kind === "attempt") setWhy("");
      if (kind === "reply") setAnswer("");
      onResult(out);
    }
    setPending(null);
  }
  async function end() {
    if (await run(() => api.endSession(sess.session_id))) onResult({ ...sess, session_over: true });
  }
  const submit = () => pattern.trim() && !sess.solved && send("attempt", { pattern, explanation: why.trim() || null });
  const sendReply = () => answer.trim() && send("reply", { message: answer.trim() });

  const fb = last?.feedback;
  const failed = error && pending === null;
  const asked = items[items.indexOf(note) - 1]?.kind;

  return (
    <div className="desk">
      <section className="desk-work" aria-label="Problem">
        <header className="desk-head">
          <p className="desk-skill"><SkillSign skill={problem.skill} status="now">{NAMES[problem.skill]}</SkillSign></p>
          <p className="desk-pos"><span className="desk-steps" aria-hidden="true">{Array.from({ length: problem.total }, (_, i) => <i key={i} className={i < problem.position - 1 ? "is-done" : i === problem.position - 1 ? "is-now" : ""} />)}</span>
            Problem {problem.position} of {problem.total}</p>
          <TimeLeft endsAt={sess.ends_at} />
          <span className="desk-end">{ending
            ? <Confirm text="End practice for this skill?" confirmLabel="End practice" onConfirm={end} onCancel={() => setEnding(false)} busy={busy} />
            : <button type="button" className="link-btn quiet" onClick={() => setEnding(true)}>End practice</button>}</span>
        </header>

        <div className="desk-task">
          <h1>{problem.title}</h1>
          <p className="desk-prompt">{problem.prompt}</p>
        </div>
        <Examples rows={problem.examples} results={fb?.examples} />

        <form className="desk-form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
          <PatternEditor label="Your pattern" value={pattern} onChange={setPattern} onSubmit={submit} inputRef={editor} mark={sess.solved ? null : mark}
                         disabled={sess.solved} invalid={last && !fb.valid && last.pattern === pattern} describedBy="last-result" />
          <div className="desk-result" id="last-result" ref={result} role="status">
            {last && (
              <div className={`verdict ${fb.correct ? "is-ok" : fb.valid ? "is-part" : "is-invalid"}`} key={last.id}>
                {fb.valid && <Ticks passed={fb.passed} total={fb.total} />}
                <p>{fb.text}{last.pattern !== pattern && <span className="last-try"> That was <code className="rx">{last.pattern}</code></span>}</p>
              </div>)}
          </div>
          {!sess.solved && (
            <>
              <details className="why">
                <summary>Say why you think it works (optional)</summary>
                <textarea className="textarea" rows={2} maxLength={2000} value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Your reasoning"
                          onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submit(); } }} />
              </details>
              <div className="desk-actions">
                <Button type="submit" variant="primary" disabled={!pattern.trim() || busy} busy={pending === "attempt"} busyText="Checking">Check my pattern<CornerDownLeft className="key-hint" aria-hidden="true" /></Button>
                <Button icon={Lightbulb} disabled={busy} busy={pending === "hint"} busyText="Finding a hint" onClick={() => send("hint")}>Hint</Button>
                <Button icon={CircleHelp} disabled={busy} busy={pending === "checkin"} busyText="One moment" onClick={() => send("checkin", { checkin: "stuck" })}>I'm stuck</Button>
                <span className="spacer" />
                <Button variant="ghost" disabled={busy} onClick={() => send("skip")}>Skip this problem</Button>
              </div>
              <p className="keys"><kbd>Enter</kbd> checks your pattern. <kbd>Ctrl</kbd> <kbd>Enter</kbd> sends what you write to the tutor.</p>
            </>
          )}
        </form>
      </section>

      <aside className="tutor" aria-labelledby="tutor">
        <header className="tutor-head">
          <h2 id="tutor">Klass Tutor</h2>
          <p role="status">{busy && pending !== "skip" ? <><Dots />Reading your work</> : ""}</p></header>
        <ErrorBox error={failed ? error : null} title="That did not go through" />
        <div aria-live="polite" aria-busy={busy}>
          {note ? <Reply key={note.id} text={note.text} asked={asked} solved={sess.solved} />
            : <div className="reply is-opening"><p><RichText text={[carried, sess.opening].filter(Boolean).join(" ")} /></p></div>}
        </div>
        {sess.checkin_due && !busy && (
          <div className="tutor-ask" role="group" aria-label="How is it going?">
            <span>How is it going?</span>
            <Button size="sm" onClick={() => send("checkin", { checkin: "stuck" })}>I'm stuck</Button>
            <Button size="sm" onClick={() => send("checkin", { checkin: "fine" })}>I'm fine</Button>
          </div>
        )}
        {(note || sess.solved) && (
          <form className="tutor-reply" onSubmit={(e) => { e.preventDefault(); sendReply(); }}>
            <label className="field-label" htmlFor="reply">{sess.solved ? "Your explanation" : "Answer the tutor"}</label>
            <textarea id="reply" ref={reply} className="textarea" rows={sess.solved ? 3 : 2} maxLength={2000} value={answer} onChange={(e) => setAnswer(e.target.value)}
                      onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); sendReply(); } }} />
            <div className="row">
              <Button type="submit" size="sm" variant={sess.solved ? "primary" : "secondary"} disabled={!answer.trim() || busy} busy={pending === "reply"} busyText="Sending">Send</Button>
              {sess.solved && <Button size="sm" variant="ghost" disabled={busy} onClick={() => send("skip")}>Go on without explaining</Button>}
            </div>
          </form>
        )}
        <Earlier items={items} latest={note} />
      </aside>
    </div>
  );
}

const KINDS = { question: ["A question for you", MessageCircleQuestion], hint: ["A hint", Lightbulb], explanation: ["An explanation", TextQuote] };

/** The active reply. Its kind comes from its words and from what the learner asked for, never from the server's action. */
function Reply({ text, asked, solved }) {
  const kind = solved ? "question" : replyKind(text, asked);
  const [label, Icon] = KINDS[kind];
  const { lead, question } = splitReply(text);
  return (
    <div className={`reply is-${kind}`}>
      <p className="reply-kind"><Icon aria-hidden="true" />{label}</p>
      {lead && <p><RichText text={lead} /></p>}
      {question && <p className="reply-question"><RichText text={question} /></p>}
    </div>
  );
}

function Earlier({ items, latest }) {
  const past = items.filter((t) => t !== latest);
  const wide = useRef(window.innerWidth >= 960);
  if (past.length < 2) return null;
  return (
    <details className="earlier" open={wide.current}>
      <summary>Earlier on this problem</summary>
      <ol>
        {past.map((t) => (
          <li key={t.id} className={`is-${t.role}`}>
            <span className="who">{t.role === "tutor" ? "Tutor" : "You"}</span>
            <div>
              {t.pattern && <MarkedPattern value={t.pattern} />}
              {t.feedback && <span className="muted">{t.feedback.text}</span>}
              {t.text && <p><RichText text={t.text} /></p>}
              {t.kind in ASKED && <span className="muted">{ASKED[t.kind]}</span>}
            </div>
          </li>
        ))}
      </ol>
    </details>
  );
}

/** Whole minutes, and only in the study. A ticking clock would add pressure for nothing. */
function TimeLeft({ endsAt }) {
  const left = () => Math.max(0, Math.ceil((new Date(endsAt) - Date.now()) / 60000));
  const [min, setMin] = useState(left);
  useEffect(() => { const t = setInterval(() => setMin(left()), 15000); return () => clearInterval(t); });  
  if (!endsAt) return null;
  return <p className="desk-time">{min > 1 ? `About ${min} minutes left for this skill` : "Last minute for this skill"}</p>;
}
