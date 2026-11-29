"""Experiment 1: front-end filter responses and Pan-Tompkins detection on all 48 records.

Outputs
-------
results/detection.json             gross Se / PPV (paper logic and ablation)
results/detection_per_record.csv   per-record TP / FN / FP
results/figures/filter_responses.png
results/figures/pt_stages.png
results/figures/front_end_example.png

Run:  python experiments/run_detection.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
from scipy import signal

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ecgarr.aami import BEAT_SYMBOLS  # noqa: E402
from ecgarr.data import ALL_RECORDS, FS, load_record  # noqa: E402
from ecgarr.detection import DetectionScore, score_detections  # noqa: E402
from ecgarr.filters import (apply_front_end, baseline_median, design_front_end,  # noqa: E402
                            zero_phase_response)
from ecgarr.pan_tompkins import bandpass_design, detect_qrs  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "results"
FIG = OUT / "figures"


def db(x: np.ndarray) -> np.ndarray:
    return 20 * np.log10(np.maximum(x, 1e-12))


def filter_figure() -> dict:
    """Plot effective (forward-backward) magnitude responses; return key attenuations."""
    fe = design_front_end(FS)
    f, mags = zero_phase_response(fe)
    _, h_pt = signal.sosfreqz(bandpass_design(FS), worN=len(f), fs=FS)
    pt = np.abs(h_pt) ** 2
    # Pan-Tompkins derivative: |H| = (fs/8)|2j sin(w) * (2 + 2 cos w)|... evaluate numerically.
    _, h_d = signal.freqz(np.array([1, 2, 0, -2, -1]) * FS / 8, worN=len(f), fs=FS)
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    ax[0].semilogx(f[1:], db(mags["bandpass"][1:]), label="band-pass 0.5-40 Hz")
    ax[0].semilogx(f[1:], db(mags["notch"][1:]), label="notch 60 Hz, Q=30")
    ax[0].semilogx(f[1:], db(mags["cascade"][1:]), "k", lw=1.2, label="cascade")
    ax[0].set(xlabel="Frequency (Hz)", ylabel="Magnitude (dB)", ylim=(-80, 5), xlim=(0.05, 180),
              title="Classification front end (zero-phase, |H|$^2$)")
    ax[0].legend(fontsize=8); ax[0].grid(True, which="both", alpha=0.3)
    ax[1].plot(f, db(pt), label="P-T band-pass 5-15 Hz")
    ax[1].plot(f, db(np.abs(h_d) / np.abs(h_d).max()), label="5-point derivative (normalised)")
    ax[1].plot(f, db(pt * np.abs(h_d) / np.abs(h_d).max()), "k", lw=1.2, label="cascade")
    ax[1].set(xlabel="Frequency (Hz)", ylabel="Magnitude (dB)", ylim=(-60, 5), xlim=(0, 60),
              title="Pan-Tompkins pre-processing")
    ax[1].legend(fontsize=8); ax[1].grid(True, alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG / "filter_responses.png", dpi=150); plt.close(fig)
    at = lambda m, hz: float(db(m[np.argmin(np.abs(f - hz))]))  # noqa: E731
    return {"bandpass_dB_at_60Hz": at(mags["bandpass"], 60), "cascade_dB_at_60Hz": at(mags["cascade"], 60),
            "cascade_dB_at_0.1Hz": at(mags["cascade"], 0.1), "cascade_dB_at_10Hz": at(mags["cascade"], 10),
            "pt_peak_Hz": float(f[np.argmax(pt * np.abs(h_d))])}


def example_figures() -> None:
    rec = load_record(105)  # noisy record: shows why each stage is needed
    sl = slice(int(60 * FS), int(70 * FS))
    t = np.arange(sl.start, sl.stop) / FS
    fe = design_front_end(FS)
    base = baseline_median(rec.signal, FS)
    fig, ax = plt.subplots(2, 1, figsize=(11, 4.5), sharex=True)
    ax[0].plot(t, rec.signal[sl], lw=0.8, label="raw MLII")
    ax[0].plot(t, base[sl], "r", lw=1, label="median baseline estimate")
    ax[1].plot(t, apply_front_end(rec.signal, fe)[sl], lw=0.8, color="k", label="front-end output")
    for a in ax:
        a.legend(fontsize=8, loc="upper right"); a.set_ylabel("mV")
    ax[1].set_xlabel("Time (s), record 105")
    fig.tight_layout(); fig.savefig(FIG / "front_end_example.png", dpi=150); plt.close(fig)

    rec = load_record(119)  # bigeminy with PVCs
    res = detect_qrs(rec.signal, FS)
    sl = slice(int(20 * 60 * FS), int(20 * 60 * FS + 8 * FS))
    t = np.arange(sl.start, sl.stop) / FS
    ref = rec.ann_samples[np.isin(rec.ann_symbols, list(BEAT_SYMBOLS))]
    fig, ax = plt.subplots(4, 1, figsize=(11, 7), sharex=True)
    in_w = lambda p: p[(p >= sl.start) & (p < sl.stop)]  # noqa: E731
    ax[0].plot(t, rec.signal[sl], lw=0.8)
    ax[0].plot(in_w(ref) / FS, rec.signal[in_w(ref)], "go", mfc="none", ms=9, label="reference beats")
    ax[0].plot(in_w(res.r_peaks) / FS, rec.signal[in_w(res.r_peaks)], "rx", label="detected")
    ax[0].legend(fontsize=8, loc="upper right"); ax[0].set_ylabel("raw (mV)")
    ax[1].plot(t, res.bandpassed[sl], lw=0.8); ax[1].set_ylabel("5-15 Hz")
    ax[2].plot(t, res.squared[sl], lw=0.8); ax[2].set_ylabel("deriv$^2$")
    ax[3].plot(t, res.integrated[sl], lw=0.8, label="MWI 150 ms")
    thr = res.threshold_i1
    m = (thr[:, 0] >= sl.start) & (thr[:, 0] < sl.stop)
    ax[3].step(thr[m, 0] / FS, thr[m, 1], "r", where="post", lw=1, label="THRESHOLD_I1")
    ax[3].legend(fontsize=8, loc="upper right"); ax[3].set_xlabel("Time (s), record 119")
    fig.tight_layout(); fig.savefig(FIG / "pt_stages.png", dpi=150); plt.close(fig)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    summary: dict = {"filters": filter_figure(), "tolerance_s": 0.150}
    example_figures()
    rows = ["record,variant,tp,fn,fp"]
    totals = {"paper": DetectionScore(0, 0, 0), "no_irregular_halving": DetectionScore(0, 0, 0)}
    for n in ALL_RECORDS:
        rec = load_record(n)
        ref = rec.ann_samples[np.isin(rec.ann_symbols, list(BEAT_SYMBOLS))]
        for variant, halving in (("paper", True), ("no_irregular_halving", False)):
            s = score_detections(ref, detect_qrs(rec.signal, FS, irregular_halving=halving).r_peaks, FS)
            totals[variant] = totals[variant] + s
            rows.append(f"{n},{variant},{s.tp},{s.fn},{s.fp}")
    summary["gross"] = {k: {"tp": v.tp, "fn": v.fn, "fp": v.fp, "se": v.sensitivity, "ppv": v.ppv, "f1": v.f1}
                        for k, v in totals.items()}
    (OUT / "detection_per_record.csv").write_text("\n".join(rows) + "\n")
    (OUT / "detection.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
