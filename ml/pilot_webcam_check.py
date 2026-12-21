"""Does the webcam confusion signal (c) track what learners say at the check-ins?

    ml/.venv/Scripts/python ml/pilot_webcam_check.py export.zip [--lookback 60]
    ml/.venv/Scripts/python ml/pilot_webcam_check.py export.zip --recalibrate ml/data/recalibrated_model.json

Input: the researcher export zip (Admin > Overview > Download export), or a folder with its CSVs.

Each "I'm stuck" / "I'm fine" check-in is an in-domain confusion label from a real learner on
the real regex tasks. For each check-in, c is the mean confusion probability of the webcam
windows in the `lookback` seconds before the learner answered (client clock, the same clock
as the windows). The script reports how well c separates "stuck" from "fine":

  - overall AUC, with a 95% interval from resampling participants (check-ins from one person
    are not independent, so a plain interval would be too narrow);
  - within-person AUC: c minus that person's own average over all their windows, which is
    what the policy needs (is this learner more confused now than usual?).

--recalibrate fits a 1-D logistic regression of "stuck" on logit(c) and writes a copy of the
browser model whose confusion output is P(stuck at a check-in) instead of P(DAiSEE confusion
label). It never touches frontend/public/webcam_model.json: copying it there is a decision for
between the pilot and the main study, never during data collection (the policy version and
its inputs must stay fixed). See ml/training_report.md for the DAiSEE results.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ML = Path(__file__).resolve().parent
MODEL = ML.parent / "frontend" / "public" / "webcam_model.json"
MIN_STUCK_FOR_RECALIBRATION = 30


def read_tables(src: Path) -> dict[str, list[dict]]:
    names = ("turns.csv", "sessions.csv", "webcam_windows.csv")
    out = {}
    if src.is_dir():
        for n in names:
            with open(src / n, newline="", encoding="utf-8") as f:
                out[n] = list(csv.DictReader(f))
    else:
        with zipfile.ZipFile(src) as z:
            for n in names:
                out[n] = list(csv.DictReader(io.StringIO(z.read(n).decode("utf-8"))))
    return out


def auc(pos: list[float], neg: list[float]):
    """Probability that a random 'stuck' check-in has a higher c than a random 'fine' one (ties 1/2)."""
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def collect(tables: dict, lookback_s: float) -> list[dict]:
    """One row per check-in that has webcam data: participant, stuck (0/1), c, c_rel."""
    who = {s["session_id"]: s["participant_id"] for s in tables["sessions.csv"]}
    windows = defaultdict(list)                       # session -> [(start, end, p)]
    person_probs = defaultdict(list)                  # participant -> all their window probabilities
    for w in tables["webcam_windows.csv"]:
        if w["confusion_prob"] == "":
            continue
        p = float(w["confusion_prob"])
        windows[w["session_id"]].append((int(w["window_start"]), int(w["window_end"]), p))
        person_probs[who.get(w["session_id"])].append(p)
    rows = []
    for t in tables["turns.csv"]:
        if t["kind"] != "checkin" or t["role"] != "learner" or t["message"] not in ("stuck", "fine"):
            continue
        if not t["client_submitted_at"]:
            continue
        end = int(t["client_submitted_at"])
        start = end - lookback_s * 1000
        probs = [p for (ws, we, p) in windows[t["session_id"]] if ws < end and we > start]
        if not probs:
            continue                                  # webcam off or no face around this check-in
        pid = who.get(t["session_id"])
        c = sum(probs) / len(probs)
        base = person_probs[pid]
        rows.append({"participant": pid, "stuck": int(t["message"] == "stuck"), "c": c,
                     "c_rel": c - sum(base) / len(base)})
    return rows


def auc_of(rows, key):
    return auc([r[key] for r in rows if r["stuck"]], [r[key] for r in rows if not r["stuck"]])


def bootstrap(rows, key, reps=2000, seed=0):
    """95% interval for the AUC, resampling participants with replacement."""
    by = defaultdict(list)
    for r in rows:
        by[r["participant"]].append(r)
    people = list(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        sample = [r for p in (rng.choice(people) for _ in people) for r in by[p]]
        a = auc_of(sample, key)
        if a is not None:
            vals.append(a)
    if len(vals) < reps / 2:
        return None
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def recalibrate(rows) -> tuple[float, float]:
    """Fit stuck ~ sigmoid(a * logit(c) + b) by Newton's method (2 parameters, no extra packages)."""
    eps = 1e-6
    xs = [math.log(max(eps, min(1 - eps, r["c"])) / (1 - max(eps, min(1 - eps, r["c"])))) for r in rows]
    ys = [r["stuck"] for r in rows]
    a, b = 1.0, 0.0
    for _ in range(50):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in zip(xs, ys):
            p = 1 / (1 + math.exp(-(a * x + b)))
            w = p * (1 - p)
            g0 += (y - p) * x; g1 += (y - p)
            h00 += w * x * x; h01 += w * x; h11 += w
        h00 += 1e-6; h11 += 1e-6                      # keeps it solvable if c barely varies
        det = h00 * h11 - h01 * h01
        da, db = (h11 * g0 - h01 * g1) / det, (h00 * g1 - h01 * g0) / det
        a, b = a + da, b + db
        if abs(da) + abs(db) < 1e-9:
            break
    return a, b


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export", help="export zip or folder of CSVs")
    ap.add_argument("--lookback", type=float, default=60, help="seconds of webcam before each check-in (default 60)")
    ap.add_argument("--recalibrate", metavar="OUT.json", help="write a recalibrated copy of the model here")
    args = ap.parse_args(argv)

    rows = collect(read_tables(Path(args.export)), args.lookback)
    n_stuck = sum(r["stuck"] for r in rows)
    people = {r["participant"] for r in rows}
    print(f"Check-ins with webcam data: {len(rows)} ({n_stuck} stuck, {len(rows) - n_stuck} fine) "
          f"from {len(people)} participants; c = mean confusion over the {args.lookback:g} s before each answer.")
    if not n_stuck or n_stuck == len(rows):
        print("Need both 'stuck' and 'fine' check-ins with webcam data to say anything.")
        return 1
    mean = lambda xs: sum(xs) / len(xs)
    print(f"Mean c: stuck {mean([r['c'] for r in rows if r['stuck']]):.3f}, "
          f"fine {mean([r['c'] for r in rows if not r['stuck']]):.3f}")
    for key, label in (("c", "Overall AUC (c)"), ("c_rel", "Within-person AUC (c minus own average)")):
        a, ci = auc_of(rows, key), bootstrap(rows, key)
        ci_txt = f", 95% interval {ci[0]:.2f} to {ci[1]:.2f} (participants resampled)" if ci else ""
        print(f"{label}: {a:.3f}{ci_txt}")
    print("0.5 = no relation. If the interval includes 0.5, the pilot does not show that c tracks "
          "self-reported confusion.")
    if len(people) < 10 or n_stuck < 20:
        print("Note: few participants or 'stuck' answers, so treat these numbers as indicative only.")

    if args.recalibrate:
        if n_stuck < MIN_STUCK_FOR_RECALIBRATION:
            print(f"Not recalibrating: {n_stuck} 'stuck' check-ins, need at least {MIN_STUCK_FOR_RECALIBRATION}.")
            return 1
        a, b = recalibrate(rows)
        model = json.loads(MODEL.read_text(encoding="utf-8"))
        conf = model["models"]["confusion"]
        # sigmoid(a * z + b) where z = intercept + coef . x, so scale and shift the linear model.
        conf["coef"] = [round(a * w, 8) for w in conf["coef"]]
        conf["intercept"] = round(a * conf["intercept"] + b, 8)
        model["recalibration"] = {"target": "P(learner answers 'stuck' at a check-in)", "a": round(a, 6),
                                  "b": round(b, 6), "check_ins": len(rows), "stuck": n_stuck,
                                  "participants": len(people), "lookback_s": args.lookback}
        Path(args.recalibrate).parent.mkdir(parents=True, exist_ok=True)
        Path(args.recalibrate).write_text(json.dumps(model, indent=1) + "\n", encoding="utf-8")
        print(f"Recalibration: stuck = sigmoid({a:.3f} * logit(c) + {b:.3f}). Wrote {args.recalibrate}.")
        if a <= 0:
            print("Warning: a <= 0 means higher c went with fewer 'stuck' answers; do not use this model.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
