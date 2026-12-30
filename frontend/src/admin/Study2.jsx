// Study 2: the same moment answered by both versions of the tutor. Raters see one reply at a time, in random
// order, and are not told which version wrote it or what the learner did next.
import { useEffect, useState } from "react";
import { courseUi } from "../courses/index.js";
import { Button, Empty, ErrorBox, Field, Loading, PageHead, RichText, useAction } from "../ui.jsx";
import { CONDITIONS, num } from "./labels.js";

const RATINGS = [["appropriate", "Appropriate"], ["partly_appropriate", "Partly appropriate"], ["not_appropriate", "Not appropriate"]];

export default function Study2({ api, role }) {
  const [round, setRound] = useState(0);
  const bump = () => setRound((x) => x + 1);
  return (
    <>
      <PageHead title="Rate interventions" lead="Does this reply suit the learner at this moment? Judge the reply on its own; the same moment can come back with another one." />
      <Next key={round} api={api} onSaved={role === "researcher" ? bump : null} />
      {role === "researcher" && <Report key={`r${round}`} api={api} onChanged={bump} />}
    </>
  );
}

function Next({ api, onSaved }) {
  const [d, setD] = useState(null);
  const [rating, setRating] = useState("");
  const [comment, setComment] = useState("");
  const load = useAction();
  const save = useAction();
  const next = () => load.run(async () => { setD(await api.study(2, "next")); setRating(""); setComment(""); });
  useEffect(() => { next(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (load.error) return <ErrorBox error={load.error} />;
  if (!d) return <Loading />;
  if (!d.item) return <Empty title={d.progress.total ? "You have rated every reply" : "No replies to rate yet"}>{d.progress.total ? `${d.progress.total} of ${d.progress.total} done.` : "The researcher first prepares pairs of replies from recorded answers."}</Empty>;
  const it = d.item, { MarkedAnswer } = courseUi(d.course);
  async function submit(e) {
    e.preventDefault();
    if (await save.run(() => api.study(2, `replies/${it.reply_id}/rating`, { rating, comment: comment.trim() || null }))) { if (onSaved) onSaved(); else next(); }
  }
  return (
    <form className="blind" onSubmit={submit}>
      <div className="stack">
        <p className="muted small">Reply {d.progress.rated + 1} of {d.progress.total}</p>
        <h2 className="section-title">{it.prompt}</h2>
        <p className="small">A correct answer: <code>{it.reference}</code></p>
        {it.context.length > 0 && <details><summary>What happened before</summary><ol className="before">{it.context.map((c, i) => <li key={i}><strong>{c.role === "tutor" || c.role === "assistant" ? "Tutor" : "Learner"}</strong> <RichText text={c.content ?? c.text ?? c.message ?? ""} /></li>)}</ol></details>}
        <div><h3>The learner sent</h3><MarkedAnswer value={it.pattern} />{it.message && <blockquote>{it.message}</blockquote>}</div>
      </div>
      <div className="stack">
        <div><h3>The tutor's reply</h3><blockquote><RichText text={it.reply} /></blockquote></div>
        <fieldset className="group"><legend>This reply is</legend>
          <div className="choice-seg large">{RATINGS.map(([k, l]) => <label key={k}><input type="radio" name="rating" checked={rating === k} onChange={() => setRating(k)} />{l}</label>)}</div></fieldset>
        <Field label="Comment" tag="optional">{(a) => <textarea {...a} className="textarea" rows={2} maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} />}</Field>
        <ErrorBox error={save.error} />
        <div><Button type="submit" variant="primary" disabled={!rating} busy={save.busy} busyText="Saving">Save and go to the next</Button></div>
      </div>
    </form>
  );
}

function Report({ api, onChanged }) {
  const [r, setR] = useState(null);
  const [n, setN] = useState(30);
  const load = useAction();
  const act = useAction();
  useEffect(() => { load.run(async () => setR(await api.study(2, "report"))); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api]);
  if (load.error) return <ErrorBox error={load.error} />;
  if (!r) return <Loading />;
  return (
    <section className="report" aria-labelledby="h-r2">
      <h2 id="h-r2" className="section-title">Result</h2>
      <p>{r.turns} moments with a reply from each version, {r.pairs_rated} with both replies rated. {r.double_rated} replies were rated by two people (weighted kappa {num(r.weighted_kappa)}).</p>
      <ErrorBox error={act.error} />
      <div className="row"><Field label="Moments to add">{(a) => <input {...a} type="number" min={1} max={500} className="input input-sm" style={{ width: 96 }} value={n} onChange={(e) => setN(e.target.value)} />}</Field>
        <Button busy={act.busy} busyText="Writing replies" onClick={async () => { if (await act.run(() => api.study(2, "pairs", { n: +n }))) onChanged(); }}>Prepare reply pairs</Button>
        <span className="caption">This calls the language model twice for each moment.</span></div>
      {r.pairs_rated > 0 && <>
        <p>The reply with diagnosis was rated higher {r.diagnosis_better} times, the same {r.same} times and lower {r.diagnosis_worse} times.</p>
        <table className="table is-plain"><thead><tr><th scope="col">Tutor version</th>{RATINGS.map(([k, l]) => <th key={k} scope="col" className="num">{l}</th>)}</tr></thead>
          <tbody>{Object.entries(CONDITIONS).map(([c, l]) => <tr key={c}><th scope="row">{l}</th>{RATINGS.map(([k]) => <td key={k} className="num">{r.ratings[c]?.[k] ?? 0}</td>)}</tr>)}</tbody></table>
        <p className="small">Ratings are counted here. The significance test is part of the analysis outside Klass.</p></>}
    </section>
  );
}
