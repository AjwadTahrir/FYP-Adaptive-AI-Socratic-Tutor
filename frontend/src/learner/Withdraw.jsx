// Withdraw: deletes every record linked to the participant code.
import { useState } from "react";
import { Check as CheckIcon, Trash2, X } from "lucide-react";
import { learnerApi } from "../lib/api.js";
import { store } from "../lib/store.js";
import { Button, Check, ErrorBox, Field, PageHead, useAction } from "../ui.jsx";

const DELETED = ["Your test answers", "Your patterns and messages", "Your questionnaire answers", "What the system recorded about your progress"];

export default function Withdraw() {
  const [code, setCode] = useState(store.get("join-draft") ? "" : store.getCode() || "");   // while someone joins, a stored code may belong to another person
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
      <div className="page status-page"><div className="measure">
        <div className="status-mark" aria-hidden="true"><CheckIcon /></div>
        <h1>You have withdrawn</h1>
        <p className="lead">All data linked to your participant code has been deleted. Thank you for your time.</p>
      </div></div>
    );
  }
  return (
    <div className="page"><div className="measure" style={{ maxWidth: 620 }}>
      <PageHead title="Withdraw and delete your data"
                lead="You can withdraw at any time without giving a reason." />
      <form className="panel" onSubmit={submit}>
        <div className="panel-body stack-lg">
          <div className="stack-sm">
            <p>This permanently deletes everything linked to your participant code. It cannot be undone.</p>
            <ul className="consequences" aria-label="What is deleted">
              {DELETED.map((d) => <li key={d}><X aria-hidden="true" />{d}</li>)}
            </ul>
          </div>
          <Field label="Participant code">
            {(a) => <input {...a} type="text" className="input code" value={code} onChange={(e) => setCode(e.target.value)}
                           autoComplete="off" autoCapitalize="characters" spellCheck={false} required style={{ maxWidth: 260, letterSpacing: "0.08em" }} />}
          </Field>
          <Check label="I want to withdraw and have my data deleted." checked={sure} onChange={(e) => setSure(e.target.checked)} />
          <ErrorBox error={error?.status === 401 ? new Error("That participant code was not found.") : error} />
          <div className="form-actions">
            <Button type="submit" variant="danger" icon={Trash2} disabled={!sure || !code.trim()} busy={busy} busyText="Deleting">
              Withdraw and delete my data
            </Button>
            <a href="#/study" className="small">Keep taking part</a>
          </div>
        </div>
      </form>
    </div></div>
  );
}
