# STATUS — ecg-arrhythmia (phase 2, updated 2026-11-30)

Repo: https://github.com/SarthakNarang123/ecg-arrhythmia

## Deliverables
- Technical report, 26 pages: `report/ecg-arrhythmia-report.pdf` (source `report/report.typ` + `prose.typ`;
  all numbers generated into `report/tables.typ` by `report/make_tables.py` from `results/`).
- One-pager: `onepager/ecg-arrhythmia-onepager.pdf` (shared template, Core math band included).
- Build: `python report/make_tables.py`, then from the portfolio root `_tools/.venv/Scripts/python ecg-arrhythmia/report/build.py`.

## Headline results (real MIT-BIH data)
- Detection, 48 records: Se 99.76 %, PPV 98.68 % (paper rules) — `results/detection.json`.
- Leak: GBM macro-F1 0.948 on a random beat split vs 0.514 on unseen patients — `results/classification.json`.
- Phase 2 (all selection by patient-grouped CV on DS1, GBM without early stopping): selected GBM on DS2
  macro-F1 0.649 [0.53, 0.67], S sensitivity 11.5 % → 31.7 % (paired +0.201 [+0.03, +0.25]); macro-F1 gain
  +0.136 [−0.01, +0.17] not significant; S PPV 36.3 % — `results/phase2/phase2.json`.
- CNN + patient channel: 0.528 ± 0.012 (phase 1: 0.454) — `results/phase2/cnn_template.json`.
- 10 pytest tests pass.

## Fixed on 2026-11-30
- GBM early stopping used a random (intra-patient) 10 % split of training beats; now `early_stopping=False`
  everywhere and all GBM results rerun (the leaky run had reported 43.4 % S sensitivity).
- One-pager bottom space filled with a Pan-Tompkins strip + DS2 confusion matrix.

## Known issues / phase 3
- No P-wave features (main missing cue for S beats); single lead; reference R peaks rather than own detections.
