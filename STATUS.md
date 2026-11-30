# STATUS — ecg-arrhythmia (end of phase 2, 2026-11-29)

Repo: https://github.com/SarthakNarang123/ecg-arrhythmia

## Deliverables
- Technical report, 26 pages: `report/ecg-arrhythmia-report.pdf` (source `report/report.typ` + `prose.typ`;
  all numbers generated into `report/tables.typ` by `report/make_tables.py` from `results/`).
- One-pager: `onepager/ecg-arrhythmia-onepager.pdf` (shared template, Core math band included).
- Build: `python report/make_tables.py`, then from the portfolio root `_tools/.venv/Scripts/python ecg-arrhythmia/report/build.py`.

## Headline results (real MIT-BIH data)
- Detection, 48 records: Se 99.76 %, PPV 98.68 % (paper rules) — `results/detection.json`.
- Leak: GBM macro-F1 0.943 on a random beat split vs 0.514 on unseen patients — `results/classification.json`.
- Phase 2 (all selection by patient-grouped CV on DS1): selected GBM on DS2 macro-F1 0.605 [0.51, 0.66],
  S sensitivity 13.6 % → 43.4 % (paired +0.298 [+0.07, +0.35]); macro-F1 gain +0.091 [−0.05, +0.17] not
  significant; S PPV 29.9 % — `results/phase2/phase2.json`.
- CNN + patient channel: 0.528 ± 0.012 (phase 1: 0.454) — `results/phase2/cnn_template.json`.
- 10 pytest tests pass.

## Known issues / phase 3
- HistGradientBoosting's default early stopping uses a random (intra-patient) 10 % split of training beats;
  switch to `early_stopping=False` or grouped validation and rerun.
- No P-wave features (main missing cue for S beats); single lead; reference R peaks rather than own detections.
- One-pager has some empty space at the bottom (template's Core-math band is non-breakable).
