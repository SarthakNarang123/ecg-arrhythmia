"""Explanatory figures for the report and one-pager (no metrics are computed here).

results/figures/signal_chain.png   block diagram of the full pipeline
results/figures/beat_anatomy.png   median MLII beat of record 100 with P/QRS/T marked
results/figures/class_examples.png median beat per AAMI class (DS1, real data)
results/figures/s_concentration.png S beats per record (top 12)
results/class_counts_per_record.json  beats per AAMI class for each of the 44 records

Run: python experiments/make_report_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from ecgarr.aami import AAMI_CLASSES  # noqa: E402
from ecgarr.beats import PRE_S, BeatSet, segment_record  # noqa: E402
from ecgarr.data import DS1, FS, load_record  # noqa: E402

FIG = Path(__file__).resolve().parents[1] / "results" / "figures"


def signal_chain() -> None:
    stages = [
        ("MIT-BIH\nMLII, 360 Hz", "#dde6f3"),
        ("Median baseline\n200 + 600 ms", "#dde6f3"),
        ("60 Hz notch\nQ = 30", "#dde6f3"),
        ("Band-pass\n0.5-40 Hz", "#dde6f3"),
        ("Beat window\n-250..+450 ms", "#e8f0e0"),
        ("RR + morphology\nfeatures / CNN", "#e8f0e0"),
        ("N S V F Q", "#f6e3d6"),
    ]
    pt = ["5-15 Hz BP", "derivative", "square", "MWI 150 ms", "adaptive\nthresholds"]
    fig, ax = plt.subplots(figsize=(12, 3.0))
    ax.set_xlim(0, 12); ax.set_ylim(0, 3); ax.axis("off")
    w, h, y = 1.45, 0.8, 1.9
    xs = np.linspace(0.1, 12 - w - 0.1, len(stages))
    for x, (s, c) in zip(xs, stages):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03", fc=c, ec="#1f4e9c"))
        ax.text(x + w / 2, y + h / 2, s, ha="center", va="center", fontsize=8.5)
    for a, b in zip(xs[:-1], xs[1:]):
        ax.annotate("", (b, y + h / 2), (a + w, y + h / 2), arrowprops=dict(arrowstyle="->", color="#1f4e9c"))
    # Pan-Tompkins branch from the raw signal, feeding R-peak positions to segmentation.
    px = np.linspace(0.9, 7.2, len(pt))
    for x, s in zip(px, pt):
        ax.add_patch(FancyBboxPatch((x, 0.25), 1.1, 0.7, boxstyle="round,pad=0.03", fc="#fbf3d6", ec="#9c7a1f"))
        ax.text(x + 0.55, 0.6, s, ha="center", va="center", fontsize=8)
    for a, b in zip(px[:-1], px[1:]):
        ax.annotate("", (b, 0.6), (a + 1.1, 0.6), arrowprops=dict(arrowstyle="->", color="#9c7a1f"))
    ax.annotate("", (px[0], 0.6), (xs[0] + w / 2, y), arrowprops=dict(arrowstyle="->", color="#9c7a1f",
                                                                     connectionstyle="angle,angleA=-90,angleB=180"))
    ax.annotate("", (xs[4] + w / 2, y), (xs[4] + w / 2, 0.98),
                arrowprops=dict(arrowstyle="->", color="#9c7a1f"))
    ax.text(8.6, 0.95, "R peaks (scored vs. annotations;\nclassification uses reference R peaks)",
            fontsize=7.5, color="#9c7a1f")
    ax.text(0.1, 2.85, "Classification front end", fontsize=9, color="#1f4e9c", weight="bold")
    ax.text(0.9, 0.02, "Pan-Tompkins detector", fontsize=9, color="#9c7a1f", weight="bold")
    fig.tight_layout(); fig.savefig(FIG / "signal_chain.png", dpi=200); plt.close(fig)


def beat_anatomy(b100: BeatSet) -> None:
    m = np.median(b100.waves[b100.labels == 0], axis=0)
    t = (np.arange(len(m)) - int(PRE_S * FS)) / FS * 1000
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.plot(t, m, "k", lw=1.2)
    for name, lo, hi, c in (("P", -200, -80, "#9c7a1f"), ("QRS", -50, 60, "#1f4e9c"), ("T", 150, 400, "#3a7d44")):
        ax.axvspan(lo, hi, color=c, alpha=0.12)
        ax.text((lo + hi) / 2, m.max() * 1.05, name, ha="center", color=c, fontsize=10, weight="bold")
    ax.set(xlabel="Time relative to R peak (ms)", ylabel="Amplitude (R-normalised)",
           title="Median normal beat, record 100 (MLII, after front end)")
    ax.set_ylim(m.min() - 0.2, m.max() * 1.25); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG / "beat_anatomy.png", dpi=170); plt.close(fig)


def class_examples(ds1: BeatSet) -> None:
    t = (np.arange(ds1.waves.shape[1]) - int(PRE_S * FS)) / FS * 1000
    fig, ax = plt.subplots(1, 5, figsize=(12, 2.6), sharey=True)
    for k, c in enumerate(AAMI_CLASSES):
        sel = ds1.waves[ds1.labels == k]
        for i in np.random.default_rng(0).choice(len(sel), min(30, len(sel)), replace=False):
            ax[k].plot(t, sel[i], color="0.75", lw=0.5)
        ax[k].plot(t, np.median(sel, 0), "k", lw=1.3)
        ax[k].set_title(f"{c}  (n={len(sel)} in DS1)", fontsize=9); ax[k].set_xlabel("ms")
    ax[0].set_ylim(-2.5, 2.5)
    fig.tight_layout(); fig.savefig(FIG / "class_examples.png", dpi=170); plt.close(fig)


def split_leak(sets: dict[int, BeatSet]) -> None:
    names = sorted(sets)
    s = np.array([np.sum(sets[n].labels == 1) for n in names])
    counts = {str(n): {c: int(np.sum(sets[n].labels == k)) for k, c in enumerate(AAMI_CLASSES)} for n in names}
    (FIG.parent / "class_counts_per_record.json").write_text(json.dumps(counts, indent=1))
    order = np.argsort(-s)[:12]
    fig, ax = plt.subplots(figsize=(6.5, 2.8))
    ax.bar([str(names[i]) for i in order], s[order], color=["#1f4e9c" if names[i] in DS1 else "#c06030" for i in order])
    ax.set(ylabel="S beats", xlabel="Record (blue = DS1, orange = DS2)",
           title="S beats are concentrated in a few patients")
    fig.tight_layout(); fig.savefig(FIG / "s_concentration.png", dpi=170); plt.close(fig)


def main() -> None:
    from ecgarr.data import DS2
    sets = {n: segment_record(load_record(n)) for n in DS1 + DS2}
    signal_chain()
    beat_anatomy(sets[100])
    class_examples(BeatSet.concat([sets[n] for n in DS1]))
    split_leak(sets)


if __name__ == "__main__":
    main()
