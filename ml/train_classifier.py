"""Train the webcam classifiers and write frontend/public/webcam_model.json.

    ml/.venv/Scripts/python ml/train_classifier.py

Input: ml/data/daisee_features.csv from ml/extract_daisee.py.

Two logistic regressions on the standardised window features:
  confusion   DAiSEE Confusion >= 1 (any confusion)   -> the policy signal c
  disengaged  DAiSEE Engagement <= 1 (low engagement) -> logged only, never used by the policy

No class weighting: the policy uses the output directly as a probability (c), so it must
stay calibrated rather than be pushed towards 0.5. C is chosen on the Validation split
(ROC AUC), the final model is refitted on Train + Validation, and Test is used once for
the reported numbers. DAiSEE's splits are by subject, so Test faces are unseen.

Writes the model JSON the browser reads (frontend/src/webcam/features.js: checkModel,
predict) and ml/training_report.md for the report.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
from features import feature_names, load_spec  # noqa: E402

DATA = ML / "data" / "daisee_features.csv"
MODEL_OUT = ML.parent / "frontend" / "public" / "webcam_model.json"
REPORT_OUT = ML / "training_report.md"
C_GRID = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0]
TARGETS = {
    "confusion": ("DAiSEE Confusion >= 1", lambda r: int(r["confusion"]) >= 1),
    "disengaged": ("DAiSEE Engagement <= 1", lambda r: int(r["engagement"]) <= 1),
}


def load(spec: dict):
    names = feature_names(spec)
    with open(DATA, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"{DATA} is empty; run ml/extract_daisee.py first")
    if any(r["spec_version"] != str(spec["version"]) for r in rows):
        raise SystemExit("features were extracted with another spec version; re-run the extraction")
    usable = [r for r in rows if r["has_features"] == "1"]
    X = np.array([[float(r[f"f_{n}"]) for n in names] for r in usable])
    split = np.array([r["split"] for r in usable])
    subject = np.array([r["subject"] for r in usable])
    return rows, usable, X, split, subject, names


def scaler(X: np.ndarray):
    mean = X.mean(axis=0)
    std = X.std(axis=0)                       # population std, as the browser divides by it
    std[std == 0] = 1.0                       # the browser also treats 0 as 1
    return mean, std


def fit(X, y, C):
    return LogisticRegression(alpha=1.0 / C, max_iter=5000).fit(X, y)   # alpha = 1/C (sklearn 1.10+)


def metrics(y, p) -> dict:
    return {"n": int(len(y)), "positive_rate": round(float(y.mean()), 4),
            "auc": round(float(roc_auc_score(y, p)), 4),
            "balanced_accuracy_at_base_rate": round(float(balanced_accuracy_score(y, p >= y.mean())), 4),
            "brier": round(float(brier_score_loss(y, p)), 4),
            "brier_base_rate_only": round(float(brier_score_loss(y, np.full_like(p, y.mean()))), 4),
            "mean_predicted": round(float(p.mean()), 4)}


def within_person(y, p, subject) -> dict:
    """The policy needs to know when a learner is confused compared with their other moments,
    not which learners are confusion-prone. So: AUC computed inside each test person (who has
    both classes), averaged. Plus a diagnostic: the AUC of scoring every clip with its person's
    own positive rate (uses the test labels, so it is not a model, only a measure of how much
    of the overall AUC person identity alone could explain)."""
    aucs = [roc_auc_score(y[subject == s], p[subject == s]) for s in np.unique(subject)
            if 0 < y[subject == s].mean() < 1]
    rate = {s: y[subject == s].mean() for s in np.unique(subject)}
    return {"within_person_auc_mean": round(float(np.mean(aucs)), 4) if aucs else None,
            "within_person_auc_min": round(float(np.min(aucs)), 4) if aucs else None,
            "within_person_auc_max": round(float(np.max(aucs)), 4) if aucs else None,
            "persons_with_both_classes": len(aucs), "persons": int(len(rate)),
            "person_rate_only_auc": round(float(roc_auc_score(y, [rate[s] for s in subject])), 4)}


def main() -> None:
    spec = load_spec()
    rows, usable, X, split, subject, names = load(spec)
    train, val, test = split == "Train", split == "Validation", split == "Test"
    trval = train | val

    out = {"status": "trained", "feature_spec_version": spec["version"], "feature_names": names,
           "trained_on": "DAiSEE (Gupta et al., 2016), 10-second clips, subject-independent splits",
           "trained_date": date.today().isoformat(), "models": {}, "evaluation": {}}
    report = []

    # Final scaler on Train + Validation, the data the final models are fitted on.
    mean, std = scaler(X[trval])
    out["mean"] = [round(float(v), 8) for v in mean]
    out["std"] = [round(float(v), 8) for v in std]

    for key, (definition, label) in TARGETS.items():
        y = np.array([int(label(r)) for r in usable])
        # 1. Choose C on Validation with a Train-only scaler.
        m_tr, s_tr = scaler(X[train])
        Z = (X - m_tr) / s_tr
        val_auc = {C: roc_auc_score(y[val], fit(Z[train], y[train], C).predict_proba(Z[val])[:, 1]) for C in C_GRID}
        best_C = max(val_auc, key=val_auc.get)
        # 2. Refit on Train + Validation, evaluate once on Test.
        Zf = (X - mean) / std
        model = fit(Zf[trval], y[trval], best_C)
        p_test = model.predict_proba(Zf[test])[:, 1]
        ev = {"definition": definition, "C": best_C, "validation_auc_by_C": {str(c): round(float(a), 4)
                                                                             for c, a in val_auc.items()},
              "test": {**metrics(y[test], p_test), **within_person(y[test], p_test, subject[test])}}
        out["models"][key] = {"coef": [round(float(v), 8) for v in model.coef_[0]],
                              "intercept": round(float(model.intercept_[0]), 8)}
        out["evaluation"][key] = ev
        top = sorted(zip(names, model.coef_[0]), key=lambda t: -abs(t[1]))[:8]
        t = ev["test"]
        report += [f"## {key}: {definition}", "",
                   f"- C chosen on Validation: {best_C} (validation AUC {val_auc[best_C]:.3f})",
                   f"- Test: n = {t['n']}, positive rate {t['positive_rate']:.3f}",
                   f"- Test ROC AUC: **{t['auc']:.3f}** (0.5 = chance)",
                   f"- Within-person test AUC (inside each of {t['persons_with_both_classes']} test persons with both "
                   f"classes, averaged): **{t['within_person_auc_mean']:.3f}** "
                   f"(range {t['within_person_auc_min']:.2f} to {t['within_person_auc_max']:.2f}). This is what matters "
                   f"in the study: telling a learner's {key} moments from their other moments.",
                   f"- Diagnostic: scoring each clip by its person's own positive rate gives AUC "
                   f"{t['person_rate_only_auc']:.3f}, so much of the overall AUC can come from recognising "
                   "which people are labelled positive often, not when.",
                   f"- Balanced accuracy (threshold = base rate): {t['balanced_accuracy_at_base_rate']:.3f}",
                   f"- Brier score: {t['brier']:.4f} (predicting the base rate only: {t['brier_base_rate_only']:.4f})",
                   f"- Mean predicted probability on Test: {t['mean_predicted']:.3f}",
                   "- Largest standardised coefficients: " + ", ".join(f"{n} {c:+.2f}" for n, c in top), ""]

    by_split = {s: sum(1 for r in rows if r["split"] == s) for s in ("Train", "Validation", "Test")}
    ok_split = {s: int(((split == s)).sum()) for s in ("Train", "Validation", "Test")}
    out["evaluation"]["clips"] = {"labelled_with_video": by_split, "with_enough_face": ok_split}
    MODEL_OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")

    header = [f"# Webcam classifier training ({date.today().isoformat()})", "",
              "Generated by `ml/train_classifier.py`. Model: `frontend/public/webcam_model.json`.", "",
              f"- Feature spec version {spec['version']}: {len(names)} features per 10-second window at "
              f"{spec['fps']} fps (MediaPipe blendshapes and head pose; see `ml/feature_spec.json`).",
              "- Clips with video and labels: " + ", ".join(f"{s} {n}" for s, n in by_split.items()),
              f"- Clips with at least {spec['min_face_frames']} face frames (used): "
              + ", ".join(f"{s} {n}" for s, n in ok_split.items()),
              "- Logistic regression, no class weighting (outputs stay calibrated probabilities), "
              "C chosen on Validation by ROC AUC, refitted on Train + Validation, Test used once.", ""]
    REPORT_OUT.write_text("\n".join(header + report), encoding="utf-8")
    print("\n".join(header + report))
    print(f"wrote {MODEL_OUT}")


if __name__ == "__main__":
    main()
