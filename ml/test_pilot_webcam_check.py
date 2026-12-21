"""Tests for ml/pilot_webcam_check.py on a synthetic export (same columns as the real one)."""
import csv
import json
import math
import random

import pilot_webcam_check as pc


def write(folder, name, cols, rows):
    with open(folder / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def make_export(folder, related=True, seed=1, people=14, checkins=8):
    """Each person has an own baseline confusion; 'stuck' check-ins follow higher c when related."""
    rng = random.Random(seed)
    sessions, windows, turns = [], [], []
    for i in range(people):
        sid, pid, base = i + 1, f"P{i:03d}", rng.uniform(0.25, 0.45)
        sessions.append([sid, pid, "adaptive"])
        t = 1_700_000_000_000
        for k in range(checkins):
            stuck = rng.random() < 0.4
            level = base + (0.12 if (stuck and related) else 0.0)
            for j in range(6):                                   # one minute of windows before the check-in
                windows.append([len(windows) + 1, sid, t + j * 10_000, t + (j + 1) * 10_000,
                                round(min(0.99, max(0.01, level + rng.gauss(0, 0.03))), 4), 0.05, 1.0])
            t += 60_000
            turns.append([len(turns) + 1, sid, "learner", "checkin", "stuck" if stuck else "fine", t - 2000, t])
            t += 30_000
        turns.append([len(turns) + 1, sid, "learner", "attempt", None, t, t + 1000])   # ignored
    write(folder, "sessions.csv", ["session_id", "participant_id", "condition"], sessions)
    write(folder, "webcam_windows.csv", ["window_id", "session_id", "window_start", "window_end",
                                         "confusion_prob", "disengaged_prob", "face_ratio"], windows)
    write(folder, "turns.csv", ["turn_id", "session_id", "role", "kind", "message", "client_shown_at",
                                "client_submitted_at"], turns)


def test_auc_basics():
    assert pc.auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert pc.auc([0.1], [0.9]) == 0.0
    assert pc.auc([0.5], [0.5]) == 0.5
    assert pc.auc([], [0.5]) is None


def test_finds_a_real_relation(tmp_path):
    make_export(tmp_path, related=True)
    rows = pc.collect(pc.read_tables(tmp_path), lookback_s=60)
    assert len(rows) == 14 * 8
    assert pc.auc_of(rows, "c_rel") > 0.85          # within person the signal is clear
    lo, hi = pc.bootstrap(rows, "c_rel", reps=300)
    assert lo > 0.5


def test_no_relation_stays_near_chance(tmp_path):
    make_export(tmp_path, related=False, seed=3)
    rows = pc.collect(pc.read_tables(tmp_path), lookback_s=60)
    lo, hi = pc.bootstrap(rows, "c_rel", reps=300)
    assert lo < 0.5 < hi


def test_lookback_excludes_old_windows(tmp_path):
    make_export(tmp_path, people=2, checkins=2)
    # 5 s lookback: only the last window before each answer overlaps.
    rows = pc.collect(pc.read_tables(tmp_path), lookback_s=5)
    assert len(rows) == 4


def test_recalibrated_model_is_sigmoid_of_scaled_logit(tmp_path, monkeypatch):
    make_export(tmp_path, people=20, checkins=8)
    model = {"models": {"confusion": {"coef": [0.4, -0.2], "intercept": -0.5}}}
    src = tmp_path / "model.json"
    src.write_text(json.dumps(model))
    monkeypatch.setattr(pc, "MODEL", src)
    out = tmp_path / "out" / "recal.json"
    assert pc.main([str(tmp_path), "--recalibrate", str(out)]) == 0
    new = json.loads(out.read_text())
    a, b = new["recalibration"]["a"], new["recalibration"]["b"]
    assert a > 0
    x = [1.3, -0.7]
    z_old = -0.5 + 0.4 * x[0] - 0.2 * x[1]
    z_new = new["models"]["confusion"]["intercept"] + sum(w * v for w, v in zip(new["models"]["confusion"]["coef"], x))
    assert math.isclose(z_new, a * z_old + b, abs_tol=1e-5)


def test_refuses_to_recalibrate_on_too_little_data(tmp_path):
    make_export(tmp_path, people=3, checkins=4)
    assert pc.main([str(tmp_path), "--recalibrate", str(tmp_path / "x.json")]) == 1
    assert not (tmp_path / "x.json").exists()
