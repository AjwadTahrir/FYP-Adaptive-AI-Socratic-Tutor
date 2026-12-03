// Withdraw: deletes every record linked to the participant code.
import { useState } from "react";
import { learnerApi } from "../lib/api.js";
import { store } from "../lib/store.js";
import { ErrorBox, useAction } from "../ui.jsx";

export default function Withdraw() {
  const [code, setCode] = useState(store.getCode() || "");
  const [sure, setSure] = useState(false);
  const [done, setDone] = useState(false);
  const { busy, error, run } = useAction();

  async function submit(e) {
    e.preventDefault();
    const c = code.trim().toUpperCase();
    const ok = await run(() => learnerApi(c).withdraw());
    if (ok) {
      if (store.getCode() === c) store.clearCode();
      setDone(true);
    }
  }

  if (done) {
    return (
      <div className="page">
        <div className="card">
          <h1>You have withdrawn</h1>
          <p>All data linked to your participant code has been deleted. Thank you for your time.</p>
        </div>
      </div>
    );
  }
  return (
    <div className="page">
      <form className="card" onSubmit={submit}>
        <h1>Withdraw from the study</h1>
        <p>
          You can withdraw at any time without giving a reason. This permanently deletes everything linked to your
          participant code: your tests, tutoring session, questionnaire and webcam estimates. It cannot be undone.
        </p>
        <label className="field">
          <span>Participant code</span>
          <input type="text" className="mono" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" required />
        </label>
        <label className="choice">
          <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />
          <span>I want to withdraw and have my data deleted.</span>
        </label>
        <ErrorBox error={error?.status === 401 ? new Error("That participant code was not found.") : error} />
        <button className="primary" disabled={!sure || !code.trim() || busy}>{busy ? "Deleting..." : "Withdraw and delete my data"}</button>
      </form>
    </div>
  );
}
