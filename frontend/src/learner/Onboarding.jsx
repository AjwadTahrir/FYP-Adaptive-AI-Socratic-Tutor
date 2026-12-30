// Joining: the study or class code, information and consent, a short profile, the participant code.
import { useEffect, useState } from "react";
import { ArrowLeft, Check as Tick, KeyRound } from "lucide-react";
import { publicApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { Button, CodeDisplay, ErrorBox, Field, Option, PageHead, Redirect, useAction } from "../ui.jsx";
import { CLASS_STATEMENTS, CONSENT_STATEMENTS, INFO_CLASS, INFO_SHEET, LEARNING_PREFERENCE, PRIOR_EXPERIENCE, STUDY_TITLE } from "./studyText.js";

const DRAFT = "join-draft";
const draft = () => store.get(DRAFT) || {};
const saveDraft = (patch) => store.set(DRAFT, { ...draft(), ...patch });

// What taking part involves, in order (from the information sheet).
const PLAN = [
  ["Read four short lessons", "About 11 minutes"],
  ["A short test", "8 questions"],
  ["Practise the four skills with a tutor", "About 40 minutes"],
  ["A second test and a questionnaire", "Same day"],
  ["A last short test", "7 days later"],
];

/** A line of letters with the word picked out: finding a word in a text, which needs no lesson to read.
    It shows no symbol and no rule, so nobody in the study learns anything before the first lesson. */
function Finder() {
  const rows = ["thequickglass", "underklassmen", "stainedgrassk", "classroomklas", "worldklassact"];
  return (
    <div className="board finder" role="img" aria-label="Rows of letters in which the word klass is found and bracketed.">
      <div aria-hidden="true">{rows.map((r) => { const i = r.indexOf("klass");
        return <p key={r}>{[...r].map((c, j) => <i key={j} className={i >= 0 && j >= i && j < i + 5 ? "is-in" : ""}>{c}</i>)}</p>; })}</div>
    </div>
  );
}

/** The front page: what Klass is, whatever the course. */
export function Welcome() {
  return <Entry title="Find out why an answer went wrong"
                lead="Klass looks for the misconception behind a wrong answer and adapts its help to it. You read a short lesson, solve problems, and a tutor works beside you." />;
}

/** The address for study invitations (#/join). It does not say that the help adapts to a misconception: only one of the
    two versions in the study does that, and knowing it could change what a participant expects. */
export function Join() {
  return <Entry title={STUDY_TITLE} lead="Read a short lesson, write a pattern, and get a question back when it does not work yet." />;
}

function Entry({ title, lead }) {
  const [code, setCode] = useState(draft().study_code || "");
  const [mine, setMine] = useState("");
  const { busy, error, run } = useAction();
  const existing = store.getCode();

  async function submit(e) {
    e.preventDefault();
    const ok = await run(() => publicApi.checkCode(code.trim()));
    if (ok) { store.set(DRAFT, { study_code: code.trim(), mode: ok.mode }); go("/consent"); }   // a fresh start: nothing of an earlier visitor stays
  }
  function resume(e) { e.preventDefault(); store.setCode(mine.trim().toUpperCase()); go("/study"); }

  return (
    <>
      <div className="entry container">
        <div className="entry-text">
          <h1>{title}</h1>
          <p className="lead">{lead}</p>
        </div>
        <Finder />
        <section className="entry-join" aria-labelledby="join">
          <h2 id="join" className="section-title">Start with a code</h2>
          <form onSubmit={submit}>
            <Field label="Study code or class code">
              {(a) => <input {...a} type="text" className="input code" value={code} onChange={(e) => setCode(e.target.value)}
                             autoComplete="off" autoCapitalize="characters" spellCheck={false} required />}
            </Field>
            <Button type="submit" variant="primary" disabled={!code.trim()} busy={busy} busyText="Checking">Join with this code</Button>
          </form>
          <ErrorBox error={error} />
          <dl className="entry-kinds">
            <div><dt>A study code</dt><dd>You take part in the research: lessons, practice and three short tests.</dd></div>
            <div><dt>A class code</dt><dd>You learn at your own pace. No tests, and not part of the study.</dd></div>
          </dl>
        </section>
        <section className="entry-resume" aria-labelledby="resume">
          <h2 id="resume" className="section-title">Come back to your work</h2>
          {existing ? (
            <><p>This browser remembers a participant code.</p>
              <div className="row"><a className="btn btn-primary" href="#/study">Continue where I stopped</a><a className="btn" href="#/return">Use a different code</a></div></>
          ) : (
            <form onSubmit={resume}>
              <Field label="Participant code" hint="The eight characters you wrote down when you joined.">
                {(a) => <input {...a} type="text" className="input code" value={mine} onChange={(e) => setMine(e.target.value)} autoComplete="off" autoCapitalize="characters" spellCheck={false} required />}
              </Field>
              <Button type="submit" disabled={!mine.trim()}>Open my work</Button>
            </form>)}
        </section>
      </div>
      <section className="entry-study" aria-labelledby="involves"><div className="container">
        <div><h2 id="involves" className="section-title">What the study involves</h2>
          <p>One session of about 75 minutes, and one short test a week later. You can stop at any time.</p></div>
        <ol className="plan">
          {PLAN.map(([what, when]) => <li key={what}><span className="plan-what">{what}</span><span className="plan-when">{when}</span></li>)}
        </ol>
      </div></section>
    </>
  );
}

function Stepper({ now }) {
  const steps = ["Information", "About you", "Your code"];
  return (
    <ol className="stepper" aria-label="Joining">
      {steps.map((s, i) => (
        <li key={s} className={i < now ? "is-done" : i === now ? "is-now" : ""} aria-current={i === now ? "step" : undefined}>
          <span className="n" aria-hidden="true">{i < now ? <Tick /> : i + 1}</span>{s}
        </li>
      ))}
    </ol>
  );
}

export function Consent() {
  const open = draft().mode === "open";
  const statements = open ? CLASS_STATEMENTS : CONSENT_STATEMENTS;
  const [ticks, setTicks] = useState(statements.map(() => false));
  if (!draft().study_code) return <Redirect to="/" />;
  const all = ticks.every(Boolean);
  return (
    <div className="page"><div className="container joining">
      <Stepper now={0} />
      <PageHead title={open ? "Before you start" : "Information and consent"}
                lead={open ? "What Klass stores and what it does with it." : "Please read this before you decide to take part."} />
      <div className="consent">
        <div className="doc">
          {(open ? INFO_CLASS : INFO_SHEET).map((s) => (
            <section key={s.heading}>
              <h2>{s.heading}</h2>
              <p>{s.body}</p>
            </section>
          ))}
        </div>
        <section className="consent-side" aria-labelledby="h-consent">
          <h2 id="h-consent" className="section-title">{open ? "Your agreement" : "Your consent"}</h2>
          <p className="muted small" role="status">{ticks.filter(Boolean).length} of {statements.length} statements ticked</p>
          <div className="option-list">
            {statements.map((t, i) => (
              <Option key={i} type="checkbox" label={t} checked={ticks[i]}
                      onChange={(e) => setTicks(ticks.map((v, j) => (j === i ? e.target.checked : v)))} />
            ))}
          </div>
          <div className="form-actions">
            <Button variant="primary" disabled={!all} onClick={() => { saveDraft({ consent: true }); go("/profile"); }}>I agree, continue</Button>
            <Button variant="ghost" icon={ArrowLeft} onClick={() => go(open ? "/" : "/join")}>Back</Button>
          </div>
          {!all && <p className="muted small">Tick every statement to continue. If you do not agree, simply close this page.</p>}
        </section>
      </div>
    </div></div>
  );
}

export function Profile() {
  const d = draft();
  const [year, setYear] = useState(d.year_of_study || "");
  const [prior, setPrior] = useState(d.prior_experience || "");
  const [pref, setPref] = useState(d.learning_preference || "");
  const { busy, error, run } = useAction();
  if (!d.study_code || !d.consent) return <Redirect to="/" />;
  const ready = year && prior && pref;

  async function submit(e) {
    e.preventDefault();
    const body = { study_code: d.study_code, consent: true, year_of_study: Number(year),
                   prior_experience: prior, learning_preference: pref };
    saveDraft(body);
    const res = await run(() => publicApi.join(body));
    if (res) {
      store.setCode(res.participant_id);
      go("/code");                     // the draft is cleared on the code screen, after this page unmounts
    }
  }

  return (
    <div className="page"><div className="container joining is-narrow">
      <Stepper now={1} />
      <PageHead title="About you" lead="Three questions, which describe the group and never single anyone out. Your name is never asked." />
      <form className="panel" onSubmit={submit}>
        <div className="panel-body stack-lg">
          <fieldset className="group">
            <legend>Year of study</legend>
            <div className="year-row">
              {[1, 2, 3, 4, 5].map((y) => <label key={y} className="pill"><input type="radio" name="year" value={y} checked={String(year) === String(y)} onChange={() => setYear(String(y))} /><span>{y === 5 ? "5 or above" : `Year ${y}`}</span></label>)}
            </div>
          </fieldset>
          <fieldset className="group">
            <legend>Experience with regular expressions</legend>
            <div className="option-list is-pairs">
              {PRIOR_EXPERIENCE.map((o) => (
                <Option key={o.value} name="prior" label={o.label} checked={prior === o.value} onChange={() => setPrior(o.value)} />
              ))}
            </div>
          </fieldset>
          <fieldset className="group">
            <legend>How do you prefer to learn?</legend>
            <div className="option-list is-pairs">
              {LEARNING_PREFERENCE.map((o) => (
                <Option key={o.value} name="pref" label={o.label} checked={pref === o.value} onChange={() => setPref(o.value)} />
              ))}
            </div>
          </fieldset>
          <div className="stack">
            <ErrorBox error={error} />
            <div className="form-actions">
              <Button icon={ArrowLeft} onClick={() => go("/consent")}>Back</Button>
              <Button type="submit" variant="primary" disabled={!ready} busy={busy} busyText="Saving">Continue</Button>
              {!ready && <span className="hint">Answer every question to continue.</span>}
            </div>
          </div>
        </div>
      </form>
    </div></div>
  );
}

export function ShowCode() {
  const code = store.getCode();
  const [saved, setSaved] = useState(false);
  const [wasStudy] = useState(() => draft().mode !== "open");
  useEffect(() => { store.remove(DRAFT); }, []);
  if (!code) return <Redirect to="/" />;
  return (
    <div className="page"><div className="container joining is-narrow">
      <Stepper now={2} />
      <section className="board ticket">
        <div className="board-text">
          <h1>This is your code</h1>
          <p>Write it down or take a screenshot. It is the only way back to your work{wasStudy ? ", to the last test," : ""} and to deleting your data.</p>
        </div>
        <CodeDisplay code={code} />
      </section>
      <div className="stack ticket-next">
        <Option type="checkbox" label="I have written down my code" sub="Nobody can look it up for you, because it is not linked to your name." checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        <div><Button variant="primary" className="btn-lg" disabled={!saved} onClick={() => go("/study")}>Start learning</Button></div>
      </div>
    </div></div>
  );
}

export function Return() {
  const [code, setCode] = useState("");
  async function submit(e) {
    e.preventDefault();
    store.setCode(code.trim().toUpperCase());
    go("/study");
  }
  return (
    <div className="page"><div className="measure" style={{ maxWidth: 560 }}>
      <PageHead title="Welcome back"
                lead="Enter the participant code you wrote down (for example, for the test 7 days after your session)." />
      <form className="panel" onSubmit={submit}>
        <div className="panel-body stack">
          <Field label="Participant code">
            {(a) => <input {...a} type="text" className="input code" value={code} onChange={(e) => setCode(e.target.value)}
                           autoComplete="off" autoCapitalize="characters" spellCheck={false} required style={{ letterSpacing: "0.08em" }} />}
          </Field>
          <div className="form-actions">
            <Button type="submit" variant="primary" icon={KeyRound} disabled={!code.trim()}>Continue</Button>
          </div>
        </div>
      </form>
    </div></div>
  );
}
