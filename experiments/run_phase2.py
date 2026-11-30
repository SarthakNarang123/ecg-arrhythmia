"""Experiment 3 (phase 2): fixing inter-patient S/F transfer without touching DS2.

Every choice below is made from **out-of-fold predictions of a 5-fold,
patient-grouped cross-validation on DS1** (``ecgarr.tuning``). DS2 is used once,
at the end, to report the selected configurations and the ablation rows
(ablation rows are reported on DS2 for information only; none of them was
selected by its DS2 score).

Stages
------
A  Feature-set ablation (GBM and LDA, sqrt class weights): RR-only variants,
   morphology-only, the phase-1 set, and per-patient-centred features.
B  Class weighting power {0, 0.5, 1} and post-hoc threshold (class-scale) tuning.
C  Small GBM hyperparameter grid.
D  Final DS1 -> DS2 evaluation with patient-bootstrap CIs, paired difference
   against the phase-1 configuration.

Outputs: results/phase2/phase2.json, results/phase2/ablation.csv,
results/figures/phase2_ablation.png, results/figures/confusion_phase2_best.png.
Run:  OMP_NUM_THREADS=3 python experiments/run_phase2.py   (~1 h)
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")  # CPU is shared with other projects

import matplotlib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ecgarr.beats import segment_record  # noqa: E402
from ecgarr.cnn import class_weights  # noqa: E402
from ecgarr.data import DS1, DS2, load_record  # noqa: E402
from ecgarr.features import center_per_record, extract_features, select_blocks  # noqa: E402
from ecgarr.metrics import bootstrap_records, confusion, macro_f1, per_class, sensitivity_of  # noqa: E402
from ecgarr.tuning import grouped_folds, oof_proba, tune_class_scales  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT, FIG, CACHE = ROOT / "results" / "phase2", ROOT / "results" / "figures", ROOT / "cache"
K = 5

RR_ALL = ("rr_abs", "rr_record", "rr_local")
MORPH = ("qrs", "twave", "summary")
FEATURE_SETS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    # name: (blocks used raw, blocks used centred per patient)
    "rr_abs": (("rr_abs",), ()),
    "rr_norm": (("rr_record", "rr_local"), ()),
    "rr_all": (RR_ALL, ()),
    "morph": (MORPH, ()),
    "all (phase 1)": (RR_ALL + MORPH, ()),
    "all centred": ((), RR_ALL + MORPH),
    "all + centred": (RR_ALL + MORPH, RR_ALL + MORPH),
    "rr_norm + morph centred": (("rr_record", "rr_local"), MORPH),
    "rr_all + morph centred": (RR_ALL, MORPH),
}


def load_features() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Feature matrix, labels and record ids for DS1 + DS2 (cached in cache/)."""
    path = CACHE / "features.npz"
    if path.exists():
        z = np.load(path)
        return z["x"], z["y"], z["rec"]
    CACHE.mkdir(exist_ok=True)
    xs, ys, rs = [], [], []
    for n in DS1 + DS2:
        b = segment_record(load_record(n))
        xs.append(extract_features(b)); ys.append(b.labels); rs.append(b.records)
    x, y, rec = np.concatenate(xs), np.concatenate(ys), np.concatenate(rs)
    np.savez(path, x=x, y=y, rec=rec)
    return x, y, rec


def build(x: np.ndarray, rec: np.ndarray, fs_name: str) -> np.ndarray:
    raw, cen = FEATURE_SETS[fs_name]
    parts = []
    if raw:
        parts.append(select_blocks(x, raw))
    if cen:
        parts.append(center_per_record(select_blocks(x, cen), rec))
    return np.concatenate(parts, 1)


def make_model(kind: str, y: np.ndarray, power: float, hp: dict | None = None):
    """Return (fit(X, y) -> model, sample_weight) for a model kind."""
    if kind == "lda":
        # Weighting for LDA = changing the class priors: priors ∝ freq^(1 - power).
        freq = np.bincount(y, minlength=5) / len(y)
        present = freq > 0
        pri = np.where(present, np.maximum(freq, 1e-12) ** (1 - power), 0)
        pri = pri[present] / pri[present].sum()
        return LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto", priors=pri), None
    hp = {"max_iter": 300, "learning_rate": 0.1, "max_leaf_nodes": 31, "l2_regularization": 1.0,
          "min_samples_leaf": 20, "early_stopping": False} | (hp or {})
    # early_stopping=False: the sklearn default holds out a random (intra-patient) 10 % of beats.
    return HistGradientBoostingClassifier(random_state=0, **hp), class_weights(y, power=power)[y]


def fit_proba(kind: str, xtr, ytr, xte, power: float, hp: dict | None = None) -> np.ndarray:
    model, w = make_model(kind, ytr, power, hp)
    if kind == "lda":
        sc = StandardScaler().fit(xtr)
        xtr, xte = sc.transform(xtr), sc.transform(xte)
        model.fit(xtr, ytr)
    else:
        model.fit(xtr, ytr, sample_weight=w)
    p = np.zeros((len(xte), 5))
    p[:, model.classes_] = model.predict_proba(xte)
    return p


def cv_eval(kind, X1, y1, folds, power=0.5, hp=None, tune=False) -> dict:
    """Pooled out-of-fold metrics on DS1 (optionally with OOF-tuned class scales)."""
    p = oof_proba(lambda tr, te: fit_proba(kind, X1[tr], y1[tr], X1[te], power, hp), y1, folds)
    s = tune_class_scales(p, y1) if tune else np.ones(5)
    c = confusion(y1, (p * s).argmax(1))
    return {"cv_macro_f1": macro_f1(c), "cv_se_S": per_class(c)["S"]["se"], "scales": s.tolist()}


def test_eval(kind, X, y, m1, m2, power=0.5, hp=None, scales=None) -> np.ndarray:
    p = fit_proba(kind, X[m1], y[m1], X[m2], power, hp)
    return (p * (np.ones(5) if scales is None else np.asarray(scales))).argmax(1)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    x, y, rec = load_features()
    m1, m2 = np.isin(rec, DS1), np.isin(rec, DS2)
    y1, y2, r1, r2 = y[m1], y[m2], rec[m1], rec[m2]
    folds = grouped_folds(y1, r1, K)
    res: dict = {"folds_records": [sorted(np.unique(r1[te]).tolist()) for _, te in folds], "stageA": [],
                 "stageB": [], "stageC": []}
    rows = []

    def record_row(stage, kind, fs, power, hp, tune, cv):
        pred = test_eval(kind, X, y, m1, m2, power, hp, cv["scales"])
        c = confusion(y2, pred)
        pc = per_class(c)
        row = {"stage": stage, "model": kind, "features": fs, "power": power, "hp": hp or {}, "tuned": tune,
               **cv, "ds2_macro_f1": macro_f1(c), "ds2_se_S": pc["S"]["se"], "ds2_ppv_S": pc["S"]["ppv"],
               "ds2_se_F": pc["F"]["se"], "ds2_se_V": pc["V"]["se"], "ds2_ppv_V": pc["V"]["ppv"]}
        rows.append(row)
        print(f"[{time.time() - t0:6.0f}s] {stage} {kind:4s} {fs:26s} p={power} tune={tune} {hp or ''} "
              f"cvF1={cv['cv_macro_f1']:.3f} cvSeS={cv['cv_se_S']:.3f} | ds2F1={row['ds2_macro_f1']:.3f} "
              f"ds2SeS={row['ds2_se_S']:.3f}", flush=True)
        return row, pred

    # ---- Stage A: feature sets ------------------------------------------------
    for fs in FEATURE_SETS:
        X = build(x, rec, fs)
        for kind in ("lda", "gbm"):
            row, _ = record_row("A", kind, fs, 0.5, None, False, cv_eval(kind, X[m1], y1, folds))
            res["stageA"].append(row)
    best_fs = {k: max((r for r in res["stageA"] if r["model"] == k), key=lambda r: r["cv_macro_f1"])["features"]
               for k in ("lda", "gbm")}
    res["best_features_by_cv"] = best_fs

    # ---- Stage B: weighting power x threshold tuning ----------------------------
    for kind in ("lda", "gbm"):
        X = build(x, rec, best_fs[kind])
        for power in (0.0, 0.5, 1.0):
            for tune in (False, True):
                row, _ = record_row("B", kind, best_fs[kind], power, None, tune,
                                    cv_eval(kind, X[m1], y1, folds, power, None, tune))
                res["stageB"].append(row)
    best_b = {k: max((r for r in res["stageB"] if r["model"] == k), key=lambda r: r["cv_macro_f1"])
              for k in ("lda", "gbm")}

    # ---- Stage C: GBM hyperparameters ----------------------------------------
    X = build(x, rec, best_fs["gbm"])
    pw, tn = best_b["gbm"]["power"], best_b["gbm"]["tuned"]
    for hp in ({"max_iter": 100, "min_samples_leaf": 20}, {"max_iter": 100, "min_samples_leaf": 200},
               {"max_iter": 300, "min_samples_leaf": 200}, {"max_iter": 300, "max_leaf_nodes": 15,
                                                            "min_samples_leaf": 200},
               {"max_iter": 100, "max_leaf_nodes": 7, "min_samples_leaf": 500, "learning_rate": 0.05}):
        row, _ = record_row("C", "gbm", best_fs["gbm"], pw, hp, tn, cv_eval("gbm", X[m1], y1, folds, pw, hp, tn))
        res["stageC"].append(row)
    gbm_best = max([best_b["gbm"]] + res["stageC"], key=lambda r: r["cv_macro_f1"])
    res["selected"] = {"lda": best_b["lda"], "gbm": gbm_best}

    # ---- Stage D: final DS2 numbers with CIs -----------------------------------
    phase1 = test_eval("gbm", build(x, rec, "all (phase 1)"), y, m1, m2, 0.5)
    final = {}
    for k, sel in res["selected"].items():
        Xk = build(x, rec, sel["features"])
        final[k] = test_eval(k, Xk, y, m1, m2, sel["power"], sel["hp"] or None, sel["scales"])
    rr_only = test_eval("gbm", build(x, rec, "rr_all"), y, m1, m2, 0.5)
    preds = {"gbm_selected": final["gbm"], "phase1_gbm": phase1, "lda_selected": final["lda"], "gbm_rr_only": rr_only}
    res["final"] = {}
    for name, stat in (("macro_f1", macro_f1), ("se_S", sensitivity_of(1)), ("se_F", sensitivity_of(3)),
                       ("se_V", sensitivity_of(2))):
        res["final"][name] = bootstrap_records(y2, preds, r2, stat)
        lda_vs = bootstrap_records(y2, {"lda_selected": final["lda"], "phase1_gbm": phase1}, r2, stat)
        res["final"][name]["lda_selected - phase1_gbm"] = lda_vs["lda_selected - phase1_gbm"]
    res["final"]["per_class"] = {k: per_class(confusion(y2, p)) for k, p in preds.items()}
    res["final"]["confusion"] = {k: confusion(y2, p).tolist() for k, p in preds.items()}
    res["seconds"] = time.time() - t0

    keys = ["stage", "model", "features", "power", "tuned", "cv_macro_f1", "cv_se_S", "ds2_macro_f1",
            "ds2_se_S", "ds2_ppv_S", "ds2_se_V", "ds2_ppv_V", "ds2_se_F"]
    lines = [",".join(keys)] + [",".join(f'"{r[k]}"' if isinstance(r[k], str) else
                                         (f"{r[k]:.4f}" if isinstance(r[k], float) else str(r[k])) for k in keys)
                                for r in rows]
    (OUT / "ablation.csv").write_text("\n".join(lines) + "\n")
    (OUT / "phase2.json").write_text(json.dumps(res, indent=2))
    plot(res)
    print(json.dumps(res["final"]["macro_f1"], indent=1), json.dumps(res["final"]["se_S"], indent=1))


def plot(res: dict) -> None:
    rows = [r for r in res["stageA"]]
    names = list(FEATURE_SETS)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for k, (metric, title) in enumerate((("cv_macro_f1", "DS1 grouped-CV macro-F1 (selection)"),
                                         ("ds2_macro_f1", "DS2 macro-F1 (held-out patients)"))):
        for i, kind in enumerate(("lda", "gbm")):
            v = [next(r[metric] for r in rows if r["model"] == kind and r["features"] == n) for n in names]
            ax[k].barh(np.arange(len(names)) + (i - 0.5) * 0.38, v, 0.38, label=kind.upper())
        ax[k].set_title(title, fontsize=10); ax[k].set_xlim(0, 0.8); ax[k].grid(axis="x", alpha=0.3)
    ax[0].set_yticks(range(len(names)), names, fontsize=8); ax[0].invert_yaxis(); ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "phase2_ablation.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
