// Screens 1-4: join with the study code, information and consent, profile and
// webcam choice, then show the participant code.
import { useEffect, useState } from "react";
import { ArrowLeft, KeyRound } from "lucide-react";
import { publicApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { Button, Check, CodeDisplay, ErrorBox, Field, Notice, Option, PageHead, Redirect, useAction } from "../ui.jsx";
import { CONSENT_STATEMENTS, INFO_SHEET, LEARNING_PREFERENCE, PRIOR_EXPERIENCE, STUDY_TITLE } from "./studyText.js";

const DRAFT = "join-draft";
const draft = () => store.get(DRAFT) || {};
const saveDraft = (patch) => store.set(DRAFT, { ...draft(), ...patch });

// What taking part involves, in order (from the information sheet).
const PLAN = [
  ["Read a short lesson", "About 5 minutes"],
  ["A short test", "Session 1"],
  ["Work through problems with the tutor", "About 25 minutes"],
  ["Another short test and a questionnaire", "Session 1"],
  ["One more short test", "7 days later"],
];

export function Join() {
  const [code, setCode] = useState(draft().study_code || "");
  const { busy, error, run } = useAction();
  const existing = store.getCode();

  async function submit(e) {
    e.preventDefault();
    const ok = await run(() => publicApi.checkCode(code.trim()));
    if (ok) { saveDraft({ study_code: code.trim() }); go("/consent"); }
  }

  return (
    <div className="container entry-hero">
      <div>
        <h1 className="entry-title">{STUDY_TITLE}</h1>
        <p className="entry-lead">{INFO_SHEET[0].body.split(". ")[0]}.</p>
        <ol className="plan" aria-label="What taking part involves">
          {PLAN.map(([what, when]) => (
            <li key={what}><span className="plan-what">{what}</span><span className="plan-when">{when}</span></li>
          ))}
        </ol>
      </div>

      <div className="entry-side">
        <form className="panel" onSubmit={submit}>
          <div className="panel-body">
            <div>
              <h2 className="section-title">Start the study</h2>
              <p className="muted small" style={{ marginTop: 6 }}>Enter the study code you were given to begin.</p>
            </div>
            <Field label="Study code">
              {(a) => <input {...a} type="text" className="input" value={code} onChange={(e) => setCode(e.target.value)}
                             autoComplete="off" autoCapitalize="characters" spellCheck={false} required />}
            </Field>
            <ErrorBox error={error} />
            <Button type="submit" variant="primary" block disabled={!code.trim()} busy={busy} busyText="Checking">Continue</Button>
          </div>
        </form>
        <p className="entry-foot">
          Already taking part?{" "}
          {existing ? <a href="#/study">Continue as <span className="mono">{existing}</span></a> : <a href="#/return">Enter your participant code</a>}
          {existing && <> or <a href="#/return">use a different code</a></>}.
        </p>
      </div>
    </div>
  );
}

function Stepper({ now }) {
  const steps = ["Information", "About you", "Your code"];
  return (
    <ol className="stepper" aria-label="Joining the study">
      {steps.map((s, i) => (
        <li key={s} className={i < now ? "is-done" : i === now ? "is-now" : ""} aria-current={i === now ? "step" : undefined}>
          <span className="n" aria-hidden="true">{i + 1}</span>{s}
        </li>
      ))}
    </ol>
  );
}

export function Consent() {
  const [ticks, setTicks] = useState(CONSENT_STATEMENTS.map(() => false));
  if (!draft().study_code) return <Redirect to="/" />;
  const all = ticks.every(Boolean);
  return (
    <div className="page"><div className="measure" style={{ maxWidth: 860 }}>
      <Stepper now={0} />
      <PageHead title="Information and consent" lead="Please read this before you decide to take part." />
      <div className="panel"><div className="panel-body doc">
        {INFO_SHEET.map((s) => (
          <section key={s.heading}>
            <h2>{s.heading}</h2>
            <p>{s.body}</p>
          </section>
        ))}
      </div></div>

      <div className="panel">
        <div className="panel-body stack">
          <h2 className="section-title">Consent</h2>
          <div className="option-list">
            {CONSENT_STATEMENTS.map((t, i) => (
              <Option key={i} type="checkbox" label={t} checked={ticks[i]}
                      onChange={(e) => setTicks(ticks.map((v, j) => (j === i ? e.target.checked : v)))} />
            ))}
          </div>
          <div className="form-actions">
            <Button icon={ArrowLeft} onClick={() => go("/")}>Back</Button>
            <Button variant="primary" disabled={!all} onClick={() => { saveDraft({ consent: true }); go("/profile"); }}>
              I agree, continue
            </Button>
            {!all && <span className="hint">Tick every statement to continue. If you do not agree, simply close this page.</span>}
          </div>
        </div>
      </div>
    </div></div>
  );
}

export function Profile() {
  const d = draft();
  const [year, setYear] = useState(d.year_of_study || "");
  const [prior, setPrior] = useState(d.prior_experience || "");
  const [pref, setPref] = useState(d.learning_preference || "");
  const [webcam, setWebcam] = useState(d.webcam_consent ?? null);
  const { busy, error, run } = useAction();
  if (!d.study_code || !d.consent) return <Redirect to="/" />;
  const ready = year && prior && pref && webcam !== null;

  async function submit(e) {
    e.preventDefault();
    const body = { study_code: d.study_code, consent: true, year_of_study: Number(year),
                   prior_experience: prior, learning_preference: pref, webcam_consent: webcam };
    saveDraft(body);
    const res = await run(() => publicApi.join(body));
    if (res) {
      store.setCode(res.participant_id);
      go("/code");                     // the draft is cleared on the code screen, after this page unmounts
    }
  }

  return (
    <div className="page"><div className="measure">
      <Stepper now={1} />
      <PageHead title="About you" lead="This helps the tutor pitch its explanations. It is not linked to your name." />
      <form className="panel" onSubmit={submit}>
        <div className="panel-body stack-lg">
          <Field label="Year of study" className="year-field">
            {(a) => (
              <select {...a} className="select" value={year} onChange={(e) => setYear(e.target.value)} required style={{ maxWidth: 260 }}>
                <option value="">Choose...</option>
                {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>{y === 5 ? "5 or above" : `Year ${y}`}</option>)}
              </select>
            )}
          </Field>
          <fieldset className="group">
            <legend>Experience with regular expressions</legend>
            <div className="option-list">
              {PRIOR_EXPERIENCE.map((o) => (
                <Option key={o.value} name="prior" label={o.label} checked={prior === o.value} onChange={() => setPrior(o.value)} />
              ))}
            </div>
          </fieldset>
          <fieldset className="group">
            <legend>How do you prefer to learn?</legend>
            <div className="option-list">
              {LEARNING_PREFERENCE.map((o) => (
                <Option key={o.value} name="pref" label={o.label} checked={pref === o.value} onChange={() => setPref(o.value)} />
              ))}
            </div>
          </fieldset>
          <fieldset className="group">
            <legend>Webcam <span className="field-tag">Optional</span></legend>
            <Notice tone="neutral">
              The webcam would only be used inside your browser. Every 10 seconds it estimates how likely you look confused
              or distracted, and how much of the time your face was in view; only those three numbers are sent. No video or
              images leave your computer, and you can switch it off at any time.
            </Notice>
            <div className="grid2">
              <Option name="webcam" label="Yes, I allow the webcam" checked={webcam === true} onChange={() => setWebcam(true)} />
              <Option name="webcam" label="No webcam" checked={webcam === false} onChange={() => setWebcam(false)} />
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
  useEffect(() => { store.remove(DRAFT); }, []);
  if (!code) return <Redirect to="/" />;
  return (
    <div className="page"><div className="measure">
      <Stepper now={2} />
      <PageHead title="Your participant code"
                lead="Write this code down or take a screenshot. You need it to take the second test in 7 days, and to withdraw your data." />
      <div className="panel"><div className="panel-body stack">
        <div><CodeDisplay code={code} /></div>
        <Check label="I have written down my code" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        <div className="form-actions">
          <Button variant="primary" disabled={!saved} onClick={() => go("/study")}>Start with a short lesson</Button>
        </div>
      </div></div>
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
      <PageHead title="Continue the study"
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
