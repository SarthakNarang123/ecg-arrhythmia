"""Experiment 4 (phase 2): CNN with a patient-normalised input channel, DS1 -> DS2.

A single variant fixed in advance (no tuning, same hyperparameters as phase 1):
input channels = [beat, beat - patient's median beat]. Three seeds; reports the
same metrics as run_classification.py plus patient-bootstrap CIs.

Output: results/phase2/cnn_template.json.   Run: python experiments/run_cnn_phase2.py (~30 min)
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import torch

from ecgarr.beats import BeatSet, segment_record
from ecgarr.cnn import predict, train_cnn
from ecgarr.data import DS1, DS2, load_record
from ecgarr.metrics import bootstrap_records, macro_f1, sensitivity_of, summarize

torch.set_num_threads(3)  # CPU is shared with other projects
OUT = Path(__file__).resolve().parents[1] / "results" / "phase2"


def main() -> None:
    beats = {n: segment_record(load_record(n)) for n in DS1 + DS2}
    ds1 = BeatSet.concat([beats[n] for n in DS1])
    ds2 = BeatSet.concat([beats[n] for n in DS2])
    runs, preds = [], {}
    for seed in (0, 1, 2):
        t0 = time.time()
        p = predict(train_cnn(ds1, seed=seed, template=True), ds2)
        preds[f"seed{seed}"] = p
        runs.append(summarize(ds2.labels, p) | {"seed": seed, "train_seconds": time.time() - t0})
        print(f"seed {seed}: macro-F1 {runs[-1]['macro_f1_NSVF']:.3f}", flush=True)
    f1 = [r["macro_f1_NSVF"] for r in runs]
    med = int(np.argsort(f1)[1])
    ci = {name: bootstrap_records(ds2.labels, {"cnn_template": preds[f"seed{med}"]}, ds2.records, stat)["cnn_template"]
          for name, stat in (("macro_f1", macro_f1), ("se_S", sensitivity_of(1)))}
    out = {"runs": runs, "macro_f1_mean": float(np.mean(f1)), "macro_f1_std": float(np.std(f1)),
           "median_seed": med, "median_seed_ci": ci}
    (OUT / "cnn_template.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
