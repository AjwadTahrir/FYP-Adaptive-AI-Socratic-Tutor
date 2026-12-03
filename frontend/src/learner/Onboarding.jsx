// Screens 1-4: join with the study code, information and consent, profile and
// webcam choice, then show the participant code.
import { useEffect, useState } from "react";
import { publicApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { ErrorBox, Redirect, useAction } from "../ui.jsx";
import { CONSENT_STATEMENTS, INFO_SHEET, LEARNING_PREFERENCE, PRIOR_EXPERIENCE, STUDY_TITLE } from "./studyText.js";

const DRAFT = "join-draft";
const draft = () => store.get(DRAFT) || {};
const saveDraft = (patch) => store.set(DRAFT, { ...draft(), ...patch });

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
    <div className="page">
      <div className="card">
        <h1>{STUDY_TITLE}</h1>
        <p>Enter the study code you were given to begin.</p>
        <form onSubmit={submit}>
          <label className="field">
            <span>Study code</span>
            <input type="text" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" required />
          </label>
          <ErrorBox error={error} />
          <button className="primary" disabled={busy || !code.trim()}>Continue</button>
        </form>
      </div>
      <div className="card">
        <p className="small muted">
          Already taking part?{" "}
          {existing ? <a href="#/study">Continue as {existing}</a> : <a href="#/return">Enter your participant code</a>}
          {existing && <> or <a href="#/return">use a different code</a></>}.
        </p>
      </div>
    </div>
  );
}

export function Consent() {
  const [ticks, setTicks] = useState(CONSENT_STATEMENTS.map(() => false));
  if (!draft().study_code) return <Redirect to="/" />;
  const all = ticks.every(Boolean);
  return (
    <div className="page">
      <div className="card">
        <h1>Information and consent</h1>
        {INFO_SHEET.map((s) => (
          <section key={s.heading}>
            <h2>{s.heading}</h2>
            <p>{s.body}</p>
          </section>
        ))}
        <h2>Consent</h2>
        {CONSENT_STATEMENTS.map((t, i) => (
          <label className="choice" key={i}>
            <input type="checkbox" checked={ticks[i]}
              onChange={(e) => setTicks(ticks.map((v, j) => (j === i ? e.target.checked : v)))} />
            <span>{t}</span>
          </label>
        ))}
        <div className="row" style={{ marginTop: 12 }}>
          <button onClick={() => go("/")}>Back</button>
          <button className="primary" disabled={!all} onClick={() => { saveDraft({ consent: true }); go("/profile"); }}>
            I agree, continue
          </button>
        </div>
        {!all && <p className="small muted" style={{ marginTop: 8 }}>Tick every statement to continue. If you do not agree, simply close this page.</p>}
      </div>
    </div>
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
    <div className="page">
      <form className="card" onSubmit={submit}>
        <h1>About you</h1>
        <p className="muted">This helps the tutor pitch its explanations. It is not linked to your name.</p>
        <label className="field">
          <span>Year of study</span>
          <select value={year} onChange={(e) => setYear(e.target.value)} required>
            <option value="">Choose...</option>
            {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>{y === 5 ? "5 or above" : `Year ${y}`}</option>)}
          </select>
        </label>
        <fieldset className="field" style={{ border: "none", padding: 0, margin: "0 0 14px" }}>
          <legend style={{ fontWeight: 600 }}>Experience with regular expressions</legend>
          {PRIOR_EXPERIENCE.map((o) => (
            <label className="choice" key={o.value}>
              <input type="radio" name="prior" checked={prior === o.value} onChange={() => setPrior(o.value)} />
              <span>{o.label}</span>
            </label>
          ))}
        </fieldset>
        <fieldset className="field" style={{ border: "none", padding: 0, margin: "0 0 14px" }}>
          <legend style={{ fontWeight: 600 }}>How do you prefer to learn?</legend>
          {LEARNING_PREFERENCE.map((o) => (
            <label className="choice" key={o.value}>
              <input type="radio" name="pref" checked={pref === o.value} onChange={() => setPref(o.value)} />
              <span>{o.label}</span>
            </label>
          ))}
        </fieldset>
        <fieldset className="field" style={{ border: "none", padding: 0, margin: "0 0 14px" }}>
          <legend style={{ fontWeight: 600 }}>Webcam (optional)</legend>
          <p className="small muted">
            The webcam would only be used inside your browser. Every 10 seconds it estimates how likely you look confused
            or distracted, and how much of the time your face was in view; only those three numbers are sent. No video or
            images leave your computer, and you can switch it off at any time.
          </p>
          <label className="choice">
            <input type="radio" name="webcam" checked={webcam === true} onChange={() => setWebcam(true)} />
            <span>Yes, I allow the webcam</span>
          </label>
          <label className="choice">
            <input type="radio" name="webcam" checked={webcam === false} onChange={() => setWebcam(false)} />
            <span>No webcam</span>
          </label>
        </fieldset>
        <ErrorBox error={error} />
        <div className="row">
          <button type="button" onClick={() => go("/consent")}>Back</button>
          <button className="primary" disabled={!ready || busy}>{busy ? "Saving..." : "Continue"}</button>
        </div>
      </form>
    </div>
  );
}

export function ShowCode() {
  const code = store.getCode();
  const [saved, setSaved] = useState(false);
  useEffect(() => { store.remove(DRAFT); }, []);
  if (!code) return <Redirect to="/" />;
  return (
    <div className="page">
      <div className="card">
        <h1>Your participant code</h1>
        <p>Write this code down or take a screenshot. You need it to take the second test in 7 days, and to withdraw your data.</p>
        <div className="code-badge" aria-label={`Participant code ${code.split("").join(" ")}`}>{code}</div>
        <label className="choice">
          <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
          <span>I have written down my code</span>
        </label>
        <button className="primary" disabled={!saved} onClick={() => go("/study")}>Start the first test</button>
      </div>
    </div>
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
    <div className="page">
      <form className="card" onSubmit={submit}>
        <h1>Continue the study</h1>
        <p>Enter the participant code you wrote down (for example, for the test 7 days after your session).</p>
        <label className="field">
          <span>Participant code</span>
          <input type="text" className="mono" value={code} onChange={(e) => setCode(e.target.value)}
                 autoComplete="off" autoCapitalize="characters" required />
        </label>
        <button className="primary" disabled={!code.trim()}>Continue</button>
      </form>
    </div>
  );
}
