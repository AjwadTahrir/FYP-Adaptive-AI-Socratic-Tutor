// The lecturer's page: which ideas the class finds hard. Totals only, and nothing for small groups.
import { useEffect, useState } from "react";
import { courseUi } from "../courses/index.js";
import { Empty, ErrorBox, Loading, PageHead, useAction } from "../ui.jsx";

export default function ClassView({ api, skills }) {
  const [skill, setSkill] = useState("");
  const [data, setData] = useState(null);
  const [open, setOpen] = useState(null);
  const load = useAction();
  useEffect(() => { load.run(async () => {
    const d = await api.classView(skill);
    setData(d); setOpen(d.misconceptions[0]?.code ?? null);
  }); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, skill]);
  const max = Math.max(1, ...(data?.misconceptions || []).map((m) => m.learners || 0));
  const shown = data?.misconceptions.some((m) => m.of != null);
  return (
    <>
      <PageHead title="Class insights" lead="Which ideas are hard: how many learners have shown each mistake at least once while practising.">
        <label className="row-tight"><span className="small">Skill</span>
          <select className="select input-sm" value={skill} onChange={(e) => setSkill(e.target.value)}>
            <option value="">All skills</option>{skills.map((s) => <option key={s.skill} value={s.skill}>{s.name}</option>)}
          </select></label>
      </PageHead>
      <ErrorBox error={load.error} />
      {!data && !load.error && <Loading />}
      {data && !shown && <Empty title="Not enough learners yet">Numbers appear once {data.min_group} learners have practised a skill. A smaller group could point at one person.</Empty>}
      {data && shown && (
        <div className="class-grid">
          <ol className="mistakes" aria-label="Mistakes, most common first">
            {data.misconceptions.map((m) => (
              <li key={m.code}>
                <button type="button" aria-pressed={open === m.code} onClick={() => setOpen(m.code)}>
                  <span className="name">{m.name}</span>
                  <span className="muted small">{m.skill_name}</span>
                  <span className="mistake-bar" aria-hidden="true">{m.learners > 0 && <i style={{ width: `${(100 * (m.learners || 0)) / max}%` }} />}</span>
                  <span className="count">{m.learners == null ? `fewer than ${data.min_group}` : `${m.learners} of ${m.of} learners`}</span>
                </button>
              </li>
            ))}
          </ol>
          {open && <Detail key={open} api={api} code={open} />}
        </div>
      )}
    </>
  );
}

function Detail({ api, code }) {
  const [d, setD] = useState(null);
  const load = useAction();
  useEffect(() => { load.run(async () => setD(await api.misconception(code))); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [api, code]);
  if (load.error) return <ErrorBox error={load.error} />;
  if (!d) return <Loading />;
  const { MarkedAnswer } = courseUi(d.course);
  const n = (v) => (v == null ? `fewer than ${d.min_group}` : v);
  return (
    <section className="mistake-detail" aria-label={d.name}>
      <h2 className="section-title">{d.name}</h2>
      <p>{d.description}</p>
      <figure className="marked"><MarkedAnswer value={d.example} /><figcaption>A typical answer when the task is: {d.example_task}</figcaption></figure>
      <dl className="pairs">
        <dt>Learners who showed it</dt><dd>{n(d.learners)}</dd>
        <dt>Later passed a check without help</dt><dd>{n(d.passed_check)}</dd>
        <dt>Made it again after targeted help</dt><dd>{n(d.returned)}</dd>
      </dl>
      <div>
        <h3>Problems that bring it out</h3>
        {d.problems.length ? <ul className="plain-list is-columns">{d.problems.map((p) => <li key={p.problem_id}><a href={`#/admin/problems/${p.problem_id}`}>{p.title}</a> <span className="muted small">{p.kind === "check" ? "check question" : "practice"}</span></li>)}</ul>
          : <p className="muted small">No active problem lists this mistake.</p>}
      </div>
      <p className="caption">The counts come from an automatic diagnosis, which can be wrong. Use them to choose what to revisit in class.</p>
    </section>
  );
}
