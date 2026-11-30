"""Experiment 2: AAMI 5-class beat classification, inter- vs intra-patient.

Protocols
---------
inter:  train on DS1 (22 patients), test on DS2 (22 *different* patients).
intra:  pool the beats of all 44 records, random stratified 80/20 beat split
        (the protocol that leaks patient identity; shown for comparison only).

Models
------
gbm:    sklearn HistGradientBoostingClassifier on RR + morphology features.
cnn:    1D CNN on the beat waveform + RR features, 3 seeds.

All hyperparameters were fixed before DS2 was evaluated (see docs/notes.md);
nothing is tuned on the test set.

Outputs: results/classification.json, results/figures/confusion_*.png,
results/figures/per_class_inter.png.   Run: python experiments/run_classification.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ecgarr.aami import AAMI_CLASSES  # noqa: E402
from ecgarr.beats import BeatSet, segment_record  # noqa: E402
from ecgarr.cnn import class_weights, predict, train_cnn  # noqa: E402
from ecgarr.data import DS1, DS2, load_record  # noqa: E402
from ecgarr.features import extract_features  # noqa: E402
from ecgarr.metrics import record_bootstrap_ci, summarize  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT, FIG = ROOT / "results", ROOT / "results" / "figures"
SEEDS = (0, 1, 2)


def load_beats() -> dict[int, BeatSet]:
    return {n: segment_record(load_record(n)) for n in DS1 + DS2}


def fit_gbm(train: BeatSet, seed: int = 0) -> HistGradientBoostingClassifier:
    w = class_weights(train.labels)[train.labels]
    # early_stopping=False: sklearn's default (on for > 10,000 samples) holds out a *random* 10 % of
    # training beats, an intra-patient split that leaked patient identity into the stopping
    # decision. Fixed after phase 2; all 300 rounds are now always used.
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31,
                                         l2_regularization=1.0, early_stopping=False, random_state=seed)
    return clf.fit(extract_features(train), train.labels, sample_weight=w)


def evaluate_gbm(train: BeatSet, test: BeatSet, protocol: str) -> dict:
    t0 = time.time()
    pred = fit_gbm(train).predict(extract_features(test))
    out = summarize(test.labels, pred) | {"train_seconds": time.time() - t0}
    out["macro_f1_ci95_record_bootstrap"] = record_bootstrap_ci(test.labels, pred, test.records)
    print(f"  [{protocol}] gbm macro-F1 {out['macro_f1_NSVF']:.3f}", flush=True)
    plot_confusion(np.array(out["confusion"]), f"GBM - {protocol}-patient", FIG / f"confusion_{protocol}_gbm.png")
    return out


def evaluate(name: str, train: BeatSet, test: BeatSet, protocol: str) -> dict:
    out: dict = {"gbm": evaluate_gbm(train, test, protocol)}
    cnn_runs, preds = [], []
    for s in SEEDS:
        t0 = time.time()
        p = predict(train_cnn(train, seed=s), test)
        preds.append(p)
        cnn_runs.append(summarize(test.labels, p) | {"seed": s, "train_seconds": time.time() - t0})
        print(f"  [{protocol}] cnn seed {s}: macro-F1 {cnn_runs[-1]['macro_f1_NSVF']:.3f}", flush=True)
    f1s = [r["macro_f1_NSVF"] for r in cnn_runs]
    out["cnn"] = {"runs": cnn_runs, "macro_f1_mean": float(np.mean(f1s)), "macro_f1_std": float(np.std(f1s))}
    best = int(np.argmin(np.abs(np.array(f1s) - np.median(f1s))))  # median seed for figures
    out["cnn"]["median_seed"] = SEEDS[best]
    out["cnn"]["median_seed_ci95_record_bootstrap"] = record_bootstrap_ci(test.labels, preds[best], test.records)
    plot_confusion(np.array(cnn_runs[best]["confusion"]), f"CNN - {protocol}-patient", FIG / f"confusion_{protocol}_cnn.png")
    return out


def plot_confusion(c: np.ndarray, title: str, path: Path) -> None:
    norm = c / np.maximum(c.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(4.2, 3.8))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            ax.text(j, i, f"{c[i, j]}\n{norm[i, j]:.0%}", ha="center", va="center", fontsize=7,
                    color="white" if norm[i, j] > 0.6 else "black")
    ax.set_xticks(range(5), AAMI_CLASSES); ax.set_yticks(range(5), AAMI_CLASSES)
    ax.set(xlabel="Predicted", ylabel="True", title=title)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plot_per_class(res: dict) -> None:
    classes = ("N", "S", "V", "F")
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for k, metric in enumerate(("se", "ppv")):
        for i, (label, pc) in enumerate((
            ("GBM inter", res["inter"]["gbm"]["per_class"]),
            ("CNN inter (median seed)", next(r for r in res["inter"]["cnn"]["runs"]
                                            if r["seed"] == res["inter"]["cnn"]["median_seed"])["per_class"]),
            ("GBM intra", res["intra"]["gbm"]["per_class"]),
        )):
            ax[k].bar(np.arange(4) + (i - 1) * 0.27, [pc[c][metric] for c in classes], 0.27, label=label)
        ax[k].set_xticks(range(4), classes); ax[k].set_title({"se": "Sensitivity", "ppv": "PPV"}[metric])
        ax[k].set_ylim(0, 1.05); ax[k].grid(axis="y", alpha=0.3)
    ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "per_class_bars.png", dpi=150); plt.close(fig)


def main(gbm_only: bool = False) -> None:
    """Run everything, or with ``gbm_only`` refit just the GBM rows and keep the stored CNN runs."""
    FIG.mkdir(parents=True, exist_ok=True)
    beats = load_beats()
    ds1 = BeatSet.concat([beats[n] for n in DS1])
    ds2 = BeatSet.concat([beats[n] for n in DS2])
    pool = BeatSet.concat([ds1, ds2])
    tr, te = train_test_split(np.arange(len(pool.labels)), test_size=0.2, random_state=0,
                              stratify=pool.labels)
    res = {"counts": {"DS1": np.bincount(ds1.labels, minlength=5).tolist(),
                      "DS2": np.bincount(ds2.labels, minlength=5).tolist()}}
    if gbm_only:
        res = json.loads((OUT / "classification.json").read_text())
        res["inter"]["gbm"] = evaluate_gbm(ds1, ds2, "inter")
        res["intra"]["gbm"] = evaluate_gbm(pool.subset(tr), pool.subset(te), "intra")
    else:
        print("inter-patient (DS1 -> DS2)", flush=True)
        res["inter"] = evaluate("inter", ds1, ds2, "inter")
        print("intra-patient (random 80/20 beats)", flush=True)
        res["intra"] = evaluate("intra", pool.subset(tr), pool.subset(te), "intra")
    plot_per_class(res)
    (OUT / "classification.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    import sys
    main(gbm_only="--gbm-only" in sys.argv)
