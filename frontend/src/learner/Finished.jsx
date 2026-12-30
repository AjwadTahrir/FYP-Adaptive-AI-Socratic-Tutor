// The end of a practice: what happened, from the learner's own record, and one next step.
import { useEffect, useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { Dot, OUTCOMES, ProblemSet, outcomeOf } from "../regex-ui.jsx";
import { Button, ErrorBox, Loading, useAction } from "../ui.jsx";
import { CoursePath, nextStep } from "./course.jsx";

const NEXT_STAGE = { posttest: "All four skills are done. A second short test comes next.", survey: "The questionnaire comes next." };

export default function Finished({ api, skill, solved, total, onDone }) {
  const [data, setData] = useState(null);
  const { error, busy, run } = useAction();
  const title = useRef(null);
  const load = () => run(async () => {
    const [record, me] = await Promise.all([api.progress(), api.me()]);
    // The map closes when a test is due, and the page then says so instead of showing it.
    const map = me.stage in NEXT_STAGE ? null : await api.skills();
    setData({ me, map, row: record.skills.find((s) => s.skill === skill) });
  });
  useEffect(() => { load(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, skill]);
  useEffect(() => { title.current?.focus(); }, [data]);
  const leave = (to) => async () => { await onDone(); window.location.hash = to; };

  if (error) return <div className="page"><div className="measure stack"><h1>Practice finished</h1><p>You solved {solved} of {total} problems. Your work is saved.</p><ErrorBox error={error} title="The summary did not load" />
    <div className="row"><Button onClick={load} busy={busy}>Load the summary again</Button><Button variant="primary" onClick={leave("/study")}>Continue</Button></div></div></div>;
  if (!data) return <div className="page"><div className="measure"><Loading text="Putting your work together" /></div></div>;
  const { row, map, me } = data;
  const kinds = row.items.map(outcomeOf);
  const count = (...k) => kinds.filter((x) => k.includes(x)).length;
  const own = count("alone", "checked"), helped = count("helped"), open = count("tried");
  const next = map && nextStep(map);
  const line = !kinds.length ? "You ended before trying a problem. The lesson is there if you want to see the ideas again."
    : own + helped === row.problems ? "You solved every problem in this skill." : own + helped ? "Your solved problems are saved." : "None of these is solved yet, and your attempts are saved.";
  return (
    <div className="done container">
      <section className="board done-board">
        <div className="board-text">
          <p className="board-label">Practice finished</p>
          <h1 ref={title} tabIndex={-1}>{row.name}</h1>
          <p>{line}</p>
        </div>
        <ProblemSet skill={skill} items={row.items} total={row.problems} large />
      </section>
      <section className="done-facts" aria-labelledby="h-record">
        <h2 id="h-record" className="section-title">What you did</h2>
        <dl className="tally">
          <div><dd>{kinds.length}<small> of {row.problems}</small></dd><dt>problems tried</dt></div>
          <div><dd>{own}</dd><dt>solved on your own or proved in a check</dt></div>
          <div><dd>{helped}</dd><dt>solved with help</dt></div>
        </dl>
        {row.items.length > 0 && <ul className="record-items">{row.items.map((i) => <li key={i.title}><Dot kind={outcomeOf(i)} /><span>{i.title}</span><span className="muted">{OUTCOMES[outcomeOf(i)]}</span></li>)}</ul>}
        {open + (row.problems - kinds.length) > 0 && me.mode === "open" && <p className="muted small">You can come back to the rest from the skill map.</p>}
      </section>
      <section className="done-next" aria-labelledby="h-next">
        <h2 id="h-next" className="section-title">What comes next</h2>
        {map ? <CoursePath map={map} /> : <p>{NEXT_STAGE[me.stage]}</p>}
        <div className="row">
          {next?.href ? <Button variant="primary" className="btn-lg" onClick={leave(next.href.slice(1))}>{next.kind === "lesson" ? `Read ${next.title}` : `Practise ${next.title}`}<ArrowRight aria-hidden="true" /></Button>
            : <Button variant="primary" className="btn-lg" onClick={leave("/study")}>{map ? "Go to Home" : "Go on"}<ArrowRight aria-hidden="true" /></Button>}
          {map && <Button className="btn-lg" onClick={leave("/learn")}>Back to the skill map</Button>}
        </div>
      </section>
    </div>
  );
}
