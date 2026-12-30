// The part of a lesson that can be handled: controls write the pattern, the strings answer at once, and the pattern
// can always be edited by hand. It runs in the browser on the lesson's own strings, never on test material, and it is
// the same for every learner.
import { useState } from "react";
import { RotateCcw } from "lucide-react";
import { compile } from "../lib/regex.js";
import { Found, PatternEditor } from "../regex-ui.jsx";
import { Button } from "../ui.jsx";

function Toggle({ on, onClick, children, label }) {
  return <button type="button" className="lab-toggle" aria-pressed={on} aria-label={label} onClick={onClick}>{children}</button>;
}

const SETS = [["a-f", "a to f", "abcdef"], ["g-z", "g to z", "ghijklmnopqrstuvwxyz"], ["A-F", "A to F", "ABCDEF"], ["0-9", "0 to 9", "0123456789"]];
function Classes({ value: v, set, find }) {
  return (
    <>
      <fieldset className="lab-group"><legend>The first place may hold</legend>
        <div className="lab-row">{SETS.map(([k, label]) => <Toggle key={k} on={v.sets.includes(k)}
          onClick={() => { const next = SETS.map(([x]) => x).filter((x) => (x === k ? !v.sets.includes(k) : v.sets.includes(x))); if (next.length) set({ sets: next }); }}>{label}</Toggle>)}</div>
      </fieldset>
      <div className="lab-tiles" role="img" aria-label="The characters that the first place accepts, when a digit follows">
        {SETS.map(([k, , chars]) => <span key={k}>{[...chars].map((c) => <i key={c} className={find?.(`${c}4`)?.[0] === 0 ? "is-in" : ""}>{c}</i>)}</span>)}
      </div>
    </>
  );
}

const HOW = [["*", "zero or more"], ["+", "one or more"], ["?", "zero or one"], ["{}", "a count"]];
function Quantifiers({ value: v, set, find }) {
  const step = (k, d) => { const n = { ...v, [k]: v[k] + d }; if (n.min >= 0 && n.max <= 6 && n.min <= n.max) set(n); };
  return (
    <>
      <fieldset className="lab-group"><legend>The letter r may appear</legend>
        <div className="lab-row">{HOW.map(([k, l]) => <Toggle key={k} on={v.how === k} onClick={() => set({ how: k })}><code>{k === "{}" ? `{${v.min},${v.max}}` : k}</code>{l}</Toggle>)}</div>
      </fieldset>
      {v.how === "{}" && (
        <div className="lab-row">{[["min", "At least"], ["max", "At most"]].map(([k, l]) => (
          <div key={k} className="stepper-n" role="group" aria-label={l}><span>{l}</span>
            <button type="button" onClick={() => step(k, -1)} aria-label={`${l}: one fewer`}>−</button><output>{v[k]}</output>
            <button type="button" onClick={() => step(k, 1)} aria-label={`${l}: one more`}>+</button></div>))}</div>)}
      <ol className="lab-counts" aria-label="Which numbers of r are accepted">
        {[0, 1, 2, 3, 4, 5, 6].map((n) => { const yes = !!find?.(`b${"r".repeat(n)}`); return <li key={n} className={yes ? "is-in" : ""}><b>{n}</b><code>b{"r".repeat(n)}</code><span className="sr-only">{yes ? "accepted" : "not accepted"}</span></li>; })}
      </ol>
    </>
  );
}

function Anchors({ value: v, set }) {
  return (
    <>
      <fieldset className="lab-group"><legend>Tie “the” to</legend>
        <div className="lab-row"><Toggle on={v.start} onClick={() => set({ start: !v.start })}><code>^</code>the start</Toggle>
          <Toggle on={v.end} onClick={() => set({ end: !v.end })}><code>$</code>the end</Toggle></div>
      </fieldset>
      <div className="lab-walls" aria-hidden="true"><i className={v.start ? "is-on" : ""} /><span className={v.start ? "is-shut" : ""}>{v.start ? "" : "anything"}</span><b>the</b><span className={v.end ? "is-shut" : ""}>{v.end ? "" : "anything"}</span><i className={v.end ? "is-on" : ""} /></div>
      <p className="lab-say">{v.start && v.end ? "Nothing else fits: the string is exactly “the”." : v.start ? "The string starts with “the”, and anything may follow." : v.end ? "The string ends with “the”, and anything may come before." : "“the” may sit anywhere in the string."}</p>
    </>
  );
}

function Groups({ value: v, set }) {
  const or = v.task === "or";
  return (
    <>
      <fieldset className="lab-group"><legend>Try it with</legend>
        <div className="lab-row"><Toggle on={!or} onClick={() => set({ task: "repeat" })}>Repeating “la”</Toggle><Toggle on={or} onClick={() => set({ task: "or" })}>“jam” or “egg”</Toggle></div>
      </fieldset>
      <fieldset className="lab-group"><legend>Round brackets</legend>
        <div className="lab-row"><Toggle on={v.group} onClick={() => set({ group: true })}>With brackets</Toggle><Toggle on={!v.group} onClick={() => set({ group: false })}>Without</Toggle></div>
      </fieldset>
      <p className="lab-reach" aria-hidden="true">{or
        ? (v.group ? <><i>^</i><b>jam</b><em>or</em><b>egg</b><i>$</i></> : <><b><i>^</i>jam</b><em>or</em><b>egg<i>$</i></b></>)
        : (v.group ? <><i>^</i><b>la</b><b>la</b><i>$</i></> : <><i>^</i>l<b>a</b><b>a</b><i>$</i></>)}</p>
      <p className="lab-say">{or ? (v.group ? "Both anchors hold for both words." : "The bar splits the anchors too: one end each.") : v.group ? "The whole “la” is one item, so it is repeated." : "Only the letter just before the count is repeated."}</p>
    </>
  );
}

// `build` gives the pattern of a setting. The first setting must give the lesson's own pattern.
const LABS = {
  classes: { View: Classes, first: { sets: ["a-f"] }, build: (v) => `[${v.sets.join("")}][0-9]` },
  quantifiers: { View: Quantifiers, first: { how: "{}", min: 2, max: 4 }, build: (v) => `^br${v.how === "{}" ? `{${v.min},${v.max}}` : v.how}$` },
  anchors: { View: Anchors, first: { start: true, end: false }, build: (v) => `${v.start ? "^" : ""}the${v.end ? "$" : ""}` },
  groups: { View: Groups, first: { task: "repeat", group: true },
    build: (v) => (v.task === "or" ? (v.group ? "^(jam|egg)$" : "^jam|egg$") : v.group ? "^(la){2}$" : "^la{2}$"),
    strings: (v) => (v.task === "or" ? ["jam", "egg", "jammed", "an egg"] : null) },
};

export default function Lab({ skill, play }) {
  const lab = LABS[skill];
  const usable = lab && lab.build(lab.first) === play.pattern;          // an edited lesson keeps its plain editor
  const [value, setValue] = useState(lab?.first);
  const [pattern, setPattern] = useState(play.pattern);
  const { find, problem } = compile(pattern);
  const strings = (usable && lab.strings?.(value)) || play.strings;
  const set = (patch) => { const v = { ...value, ...patch }; setValue(v); setPattern(lab.build(v)); };
  const byHand = usable && pattern !== lab.build(value);
  const reset = () => { setValue(lab?.first); setPattern(play.pattern); };
  const found = find ? strings.filter((s) => find(s)).length : 0;
  return (
    <section className="lab" aria-labelledby="lab">
      <header><h2 id="lab">Change it and watch</h2><p>{usable ? "Use the controls or edit the pattern yourself. The strings answer at once." : "Edit the pattern. The lit part of each string is what it finds."}</p></header>
      {usable && <div className="lab-controls"><lab.View value={value} set={set} find={find} /></div>}
      <div className="lab-bench">
        <PatternEditor label="Pattern" value={pattern} onChange={setPattern} />
        <div className="lab-under"><span>{byHand ? "Edited by hand" : ""}</span>
          <Button size="sm" variant="ghost" icon={RotateCcw} onClick={reset} disabled={pattern === play.pattern && !byHand}>Reset pattern</Button></div>
        <p className="sr-only" role="status">{problem || `${found} of ${strings.length} strings match.`}</p>
        {problem && <p className="lab-problem" aria-hidden="true">{problem}</p>}
        <ul className="lab-strings">
          {strings.map((s) => { const at = find?.(s); return <li key={s} className={at ? "is-on" : ""}><Found text={s} at={at} /><span>{!find ? "–" : at ? "match" : "no match"}</span></li>; })}
        </ul>
      </div>
    </section>
  );
}
