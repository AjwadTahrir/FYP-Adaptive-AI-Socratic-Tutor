"""Option 3 experiment: do richer window features detect confusion better?

    ml/.venv/Scripts/python ml/experiment_features.py

Input: ml/data/frames/*.npz (ml/extract_frames.py) and the labels/splits in
ml/data/daisee_features.csv (ml/extract_daisee.py).

Feature sets, each a superset of the one before:
  v1        the current spec: 19 blendshapes (mean, std), head pose (mean, std, absmean), face ratio
  all52     all 52 blendshapes (mean, std) + the same pose and face ratio
  +peaks    + 90th percentile of each blendshape (brief expressions)
  +motion   + mean absolute frame-to-frame change of each blendshape
  +head     + head speed (pitch, yaw, roll), share of frames looking away (|yaw| or |pitch| > 20 deg),
              blink rate (eyeBlink rising through 0.5, per window)

Decision rule, fixed before running: a set replaces v1 only if its Validation within-person
AUC beats v1's by at least 0.02. Each set's regularisation C is chosen on Validation
(within-person AUC). Test is scored once, for v1 and the chosen set only, and written to
ml/feature_experiment.md.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
from features import load_spec  # noqa: E402

FRAMES = ML / "data" / "frames"
LABELS = ML / "data" / "daisee_features.csv"
REPORT = ML / "feature_experiment.md"
C_GRID = [0.00001, 0.00003, 0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03, 0.1]
MIN_GAIN = 0.02
LOOK_AWAY_DEG = 20.0


def window_features(values: np.ndarray, face: np.ndarray, cols: list[str], spec: dict) -> dict[str, dict]:
    """All candidate features for one clip, grouped by feature set name, or None if too few faces."""
    f = values[face]
    if len(f) < spec["min_face_frames"]:
        return None
    ratio = face.mean()
    idx = {c: i for i, c in enumerate(cols)}
    pose = {a: f[:, idx[a]] for a in ("pitch", "yaw", "roll")}
    shapes = [c for c in cols[3:] if c != "_neutral"]
    pose_feats = {}
    for a, x in pose.items():
        pose_feats.update({f"{a}_mean": x.mean(), f"{a}_std": x.std(), f"{a}_absmean": np.abs(x).mean()})

    def bs(names, stats):
        out = {}
        for n in names:
            x = f[:, idx[n]]
            for s in stats:
                out[f"{n}_{s}"] = {"mean": x.mean(), "std": x.std(), "p90": np.percentile(x, 90)}[s]
        return out

    # frame-to-frame change only between consecutive frames that both have a face
    both = face[1:] & face[:-1]
    diffs = np.abs(np.diff(values, axis=0))[both] if both.any() else np.zeros((1, values.shape[1]))
    motion = {f"{n}_motion": diffs[:, idx[n]].mean() for n in shapes}
    blink = (f[:, idx["eyeBlinkLeft"]] + f[:, idx["eyeBlinkRight"]]) / 2
    head = {f"{a}_speed": diffs[:, idx[a]].mean() for a in ("pitch", "yaw", "roll")}
    head["look_away"] = float(((np.abs(pose["yaw"]) > LOOK_AWAY_DEG) | (np.abs(pose["pitch"]) > LOOK_AWAY_DEG)).mean())
    head["blink_rate"] = float(((blink[1:] >= 0.5) & (blink[:-1] < 0.5)).sum())

    v1 = {**bs(spec["blendshapes"], ["mean", "std"]), **pose_feats, "face_ratio": ratio}
    all52 = {**bs(shapes, ["mean", "std"]), **pose_feats, "face_ratio": ratio}
    peaks = {**all52, **bs(shapes, ["p90"])}
    mot = {**peaks, **motion}
    return {"v1": v1, "all52": all52, "+peaks": peaks, "+motion": mot, "+head": {**mot, **head}}


def within_auc(y, p, subj):
    aucs = [roc_auc_score(y[subj == s], p[subj == s]) for s in np.unique(subj) if 0 < y[subj == s].mean() < 1]
    return float(np.mean(aucs))


def standardise(X, fit_mask):
    m, s = X[fit_mask].mean(0), X[fit_mask].std(0)
    s[s == 0] = 1
    return (X - m) / s


def lr(C):
    return LogisticRegression(alpha=1.0 / C, max_iter=5000)


def main() -> None:
    spec = load_spec()
    cols = json.loads((FRAMES / "_meta.json").read_text(encoding="utf-8"))["columns"]
    with open(LABELS, newline="", encoding="utf-8") as f:
        labels = {r["clip"]: r for r in csv.DictReader(f)}
    feats, meta = {}, []
    for clip, r in labels.items():
        p = FRAMES / f"{clip}.npz"
        if not p.exists():
            continue
        d = np.load(p)
        w = window_features(d["values"], d["face"], cols, spec)
        if w is None:
            continue
        for k, v in w.items():
            feats.setdefault(k, []).append(list(v.values()))
        meta.append((r["split"], r["subject"], int(int(r["confusion"]) >= 1)))
    split = np.array([m[0] for m in meta]); subj = np.array([m[1] for m in meta]); y = np.array([m[2] for m in meta])
    tr, va, te = split == "Train", split == "Validation", split == "Test"
    print(f"clips: train {tr.sum()}, validation {va.sum()}, test {te.sum()}")

    results = {}
    for k, rows in feats.items():
        X = np.nan_to_num(np.array(rows, dtype=float))
        Z = standardise(X, tr)
        best = None
        for C in C_GRID:
            p = lr(C).fit(Z[tr], y[tr]).predict_proba(Z[va])[:, 1]
            score = (within_auc(y[va], p, subj[va]), roc_auc_score(y[va], p), C)
            best = max(best, score) if best else score
        results[k] = {"n_features": X.shape[1], "val_within": best[0], "val_overall": best[1], "C": best[2], "X": X}
        print(f"{k:8s} {X.shape[1]:4d} features  validation within-person AUC {best[0]:.3f}  overall {best[1]:.3f}  (C={best[2]})")

    base = results["v1"]["val_within"]
    winner = max((k for k in results if k != "v1"), key=lambda k: results[k]["val_within"])
    adopt = results[winner]["val_within"] - base >= MIN_GAIN
    chosen = winner if adopt else "v1"

    test = {}
    trva = tr | va
    for k in dict.fromkeys(["v1", winner]):
        Z = standardise(results[k]["X"], trva)
        p = lr(results[k]["C"]).fit(Z[trva], y[trva]).predict_proba(Z[te])[:, 1]
        test[k] = (within_auc(y[te], p, subj[te]), roc_auc_score(y[te], p))

    lines = ["# Feature experiment: richer webcam features for confusion", "",
             "Generated by `ml/experiment_features.py`. Label: DAiSEE Confusion >= 1. Logistic regression, "
             "C chosen per set on Validation (within-person AUC).", "",
             f"Rule fixed in advance: replace v1 only if Validation within-person AUC improves by >= {MIN_GAIN}.", "",
             "| Feature set | Features | Validation within-person AUC | Validation overall AUC |", "|---|---|---|---|"]
    lines += [f"| {k} | {r['n_features']} | {r['val_within']:.3f} | {r['val_overall']:.3f} |" for k, r in results.items()]
    lines += ["", f"Best richer set: **{winner}** ({results[winner]['val_within'] - base:+.3f} within-person on Validation). "
              + (f"Meets the rule: adopt {winner}." if adopt else "Does not meet the rule: keep v1."), "",
              "Test (scored once, after the decision):", "", "| Feature set | Test within-person AUC | Test overall AUC |", "|---|---|---|"]
    lines += [f"| {k} | {w:.3f} | {o:.3f} |" for k, (w, o) in test.items()]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-(len(test) + 6):]))
    print(f"decision: {chosen}; wrote {REPORT}")


if __name__ == "__main__":
    main()
