"""Compact evidence strip for the one-pager: Pan-Tompkins on real ECG + DS2 confusion matrix.

Left: 6 s of record 119 (bigeminy) with reference beats, detections and the integrated
signal with its adaptive threshold. Right: row-normalised DS2 confusion matrix of the
GBM selected by DS1 cross-validation (from results/phase2/phase2.json).

Output: results/figures/onepager_strip.png.   Run: python experiments/make_onepager_strip.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ecgarr.aami import AAMI_CLASSES, BEAT_SYMBOLS  # noqa: E402
from ecgarr.data import FS, load_record  # noqa: E402
from ecgarr.pan_tompkins import detect_qrs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    rec = load_record(119)
    res = detect_qrs(rec.signal, FS)
    sl = slice(int(1200 * FS), int(1206 * FS))
    t = np.arange(sl.start, sl.stop) / FS - 1200
    ref = rec.ann_samples[np.isin(rec.ann_symbols, list(BEAT_SYMBOLS))]
    inw = lambda p: p[(p >= sl.start) & (p < sl.stop)]  # noqa: E731

    # One row: ECG with detections, the integrated signal + threshold overlaid on a twin axis.
    fig = plt.figure(figsize=(8.6, 1.2))
    gs = fig.add_gridspec(1, 2, width_ratios=(4.6, 1), wspace=0.06)
    a0, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    a1 = a0.twinx()
    a1.fill_between(t, res.integrated[sl], color="#1f4e9c", alpha=0.18, lw=0, label="integrated (MWI)")
    thr = res.threshold_i1
    m = (thr[:, 0] >= sl.start) & (thr[:, 0] < sl.stop)
    a1.step(thr[m, 0] / FS - 1200, thr[m, 1], color="#1f4e9c", where="post", lw=0.8, label="adaptive threshold")
    a1.set_yticks([]); a1.set_ylim(0, res.integrated[sl].max() * 1.15)
    a0.plot(t, rec.signal[sl], lw=0.7, color="k", zorder=3)
    a0.plot(inw(ref) / FS - 1200, rec.signal[inw(ref)], "o", mfc="none", mec="#2a8a3a", ms=6, label="reference beat")
    a0.plot(inw(res.r_peaks) / FS - 1200, rec.signal[inw(res.r_peaks)], "x", color="#c03020", ms=5, label="detected")
    a0.set_zorder(a1.get_zorder() + 1); a0.patch.set_visible(False)
    h0, l0 = a0.get_legend_handles_labels(); h1, l1 = a1.get_legend_handles_labels()
    a0.legend(h0 + h1, l0 + l1, fontsize=6, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, frameon=False, borderaxespad=0.1)
    a0.set_yticks([]); a0.set_xlim(0, 6); a0.tick_params(labelsize=5.5, pad=1)
    a0.set_xlabel("time (s), record 119", fontsize=6, labelpad=1)
    a0.set_ylim(rec.signal[sl].min() - 0.3, rec.signal[sl].max() + 0.3)

    c = np.array(json.loads((ROOT / "results" / "phase2" / "phase2.json").read_text())
                 ["final"]["confusion"]["gbm_selected"])[:4, :4]  # Q has 7 test beats
    n = c / np.maximum(c.sum(1, keepdims=True), 1)
    a2.imshow(n, cmap="Blues", vmin=0, vmax=1)
    for i in range(4):
        for j in range(4):
            a2.text(j, i, f"{n[i, j]:.0%}", ha="center", va="center", fontsize=6,
                    color="white" if n[i, j] > 0.6 else "black")
    a2.set_xticks(range(4), AAMI_CLASSES[:4], fontsize=5.5); a2.set_yticks(range(4), AAMI_CLASSES[:4], fontsize=5.5)
    a2.set_xlabel("predicted", fontsize=5.5, labelpad=1); a2.set_ylabel("true (DS2)", fontsize=5.5, labelpad=1)
    a2.tick_params(length=0)
    fig.savefig(ROOT / "results" / "figures" / "onepager_strip.png", dpi=250, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
