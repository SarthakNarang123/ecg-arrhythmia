"""Confusion-matrix figure for the CV-selected phase-2 GBM (reads results/phase2/phase2.json).

Run: python experiments/plot_phase2_confusion.py
"""

from pathlib import Path
import json

import numpy as np

from run_classification import plot_confusion

ROOT = Path(__file__).resolve().parents[1]
res = json.loads((ROOT / "results" / "phase2" / "phase2.json").read_text())
plot_confusion(np.array(res["final"]["confusion"]["gbm_selected"]), "GBM selected by DS1 CV - DS2",
               ROOT / "results" / "figures" / "confusion_phase2_best.png")

# ---- Summary bars: DS2 macro-F1 and S sensitivity with patient-bootstrap CIs ----
import matplotlib.pyplot as plt  # noqa: E402

fin = res["final"]
names = {"phase1_gbm": "GBM, phase 1", "gbm_rr_only": "GBM, RR only", "lda_selected": "LDA, CV-selected",
         "gbm_selected": "GBM, CV-selected"}
fig, ax = plt.subplots(1, 2, figsize=(7.5, 2.6), sharey=True)
for k, (metric, title) in enumerate((("macro_f1", "DS2 macro-F1 (N,S,V,F)"), ("se_S", "DS2 S sensitivity"))):
    pts = [fin[metric][n] for n in names]
    y = np.arange(len(names))
    ax[k].barh(y, [p[0] for p in pts], color=["#9aa5b8", "#9aa5b8", "#9aa5b8", "#1f4e9c"])
    ax[k].errorbar([p[0] for p in pts], y, xerr=[[p[0] - p[1] for p in pts], [p[2] - p[0] for p in pts]],
                   fmt="none", ecolor="k", capsize=3, lw=1)
    ax[k].set_title(title, fontsize=9); ax[k].set_xlim(0, 0.85); ax[k].grid(axis="x", alpha=0.3)
ax[0].set_yticks(y, list(names.values()), fontsize=8); ax[0].invert_yaxis()
fig.tight_layout(); fig.savefig(ROOT / "results" / "figures" / "phase2_final_bars.png", dpi=200); plt.close(fig)
