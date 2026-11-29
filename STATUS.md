# STATUS — ecg-arrhythmia (end of phase 1, 2026-11-29)

Repo: https://github.com/SarthakNarang123/ecg-arrhythmia

## What works
- Data pipeline: `scripts/download_data.py` (PhysioNet mitdb), MLII lead by name, AAMI EC57 mapping, de Chazal DS1/DS2.
- Front end: median baseline removal + 60 Hz notch + 0.5–40 Hz zero-phase Butterworth, with measured responses.
- Pan-Tompkins detector implemented from the paper, scored with the 150 ms EC57 window.
- GBM (RR + morphology) baseline and 1D CNN (RR fused), inter- and intra-patient evaluation, patient bootstrap CI.
- 9 pytest tests pass (synthetic signals, no download needed).

## Headline results (real MIT-BIH data)
- Detection, 48 records: Se 99.76 %, PPV 98.68 % (paper logic); Se 99.60 %, PPV 99.39 % without irregular-RR halving — `results/detection.json`.
- Inter-patient macro-F1 (N,S,V,F): GBM 0.514 (CI 0.47–0.58), CNN 0.454 ± 0.012 — `results/classification.json`.
- Intra-patient macro-F1: GBM 0.943, CNN 0.908 → the leaky split inflates macro-F1 by ~0.43.
- Weakness: inter-patient S sensitivity ~14–18 %, F never detected.
- Figures: `results/figures/` (filter responses, front-end example, Pan-Tompkins stages, confusion matrices, per-class bars).

## Left for phase 2
- Patient-grouped CV on DS1 for tuning; LDA / RR-only baselines and feature ablations to fix S transfer.
- CNN with patient-template channel; sampling vs weighting ablation; more seeds.
- End-to-end evaluation on our own detected beats; VF-segment exclusion for record 207.
- Technical report and one-pager.
