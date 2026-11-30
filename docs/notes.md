# Lab notebook

## 2026-11-29 — phase 1

### Setup
- Venv with `--system-site-packages` (reuses global torch/numpy/sklearn); only `wfdb` added.
- MIT-BIH downloaded with `wfdb.dl_database("mitdb")`, 48 records, 90 MB, gitignored.
- Lead selected **by name** (`MLII`): record 114 has its channels swapped; 102 and 104 have no MLII
  (they are paced and excluded from classification anyway, but are kept for detector scoring using channel 0).

### Front end decisions
- Baseline: de Chazal's 200 ms + 600 ms median cascade rather than a linear high-pass, because a
  median does not ring after the large QRS.
- Band-pass 0.5–40 Hz Butterworth, 2nd-order prototype, forward-backward. Measured: the band-pass
  alone gives only −17.5 dB at 60 Hz, which is why the separate notch exists; with the notch the
  cascade is −91 dB at 60 Hz (`results/detection.json` → `filters`).
- Everything zero-phase, so this is an offline (Holter-style) pipeline, not real-time. Stated in docstrings.
- 0.5 Hz is above the 0.05 Hz diagnostic-grade low cutoff; acceptable for beat classification
  (ST-segment analysis would need a lower cutoff).

### Pan-Tompkins
- Implemented from the paper with centred (non-causal) filters scaled to 360 Hz; deviations listed in
  the module docstring.
- Result: Se 99.76 %, PPV 98.68 % with the paper's "halve thresholds when RR is irregular" rule;
  disabling it trades sensitivity for PPV (Se 99.60 %, PPV 99.39 %) and gives the higher F1.
  Kept the paper's behaviour as default and report both.
- Error concentration: record 207 (459 FP; ventricular flutter is not beat-annotated, many papers
  exclude those segments; I did **not**), record 108 (763 FP; tall P waves and noise; drops to 186 FP without the halving rule).
- No exclusion of the first 5 minutes or of VF segments; numbers are over whole records.

### Classification
- Beats cut at **reference** annotations (standard), so classification is not mixed with detector errors.
- Hyperparameters (GBM: 300 iterations, lr 0.1, 31 leaves, L2 1.0; CNN: 12 epochs, Adam 1e-3, batch 256,
  cosine LR, sqrt inverse-frequency class weights) were set once before the first run and **not** changed
  after seeing DS2. There is no DS1-internal validation yet (phase 2: patient-grouped CV on DS1).
- Class counts: DS1 N/S/V/F/Q = 45848/944/3788/414/8, DS2 = 44240/1837/3220/388/7.
- Macro-F1 averages N, S, V, F only: Q has 7 test beats.

### Findings (first run)
- Inter-patient GBM macro-F1 0.514 (patient-bootstrap CI 0.47–0.58); CNN 0.454 ± 0.012 (3 seeds).
- Intra-patient: GBM 0.943, CNN 0.908. **The leaky split inflates macro-F1 by ~0.43–0.45.**
- V transfers across patients (GBM Se 93 %, PPV 91 %). S fails (GBM Se 14 %, CNN 18 %) and F is never
  detected inter-patient. de Chazal et al. reported far better S sensitivity with linear discriminants
  on similar features, so my GBM is most likely **overfitting patient-specific morphology** in DS1 —
  the 944 S beats in DS1 come mainly from a few records (209: 383, 201: 128, 207: 107, 118: 96, 220: 94,
  223: 73), so the model sees S morphology from only ~6 patients. DS2's S beats are dominated by record 232.
- The CNN loses to the GBM inter-patient and has much lower V PPV (51 %): many N beats in unseen patients
  are called V. Morphology learned end-to-end transfers worse than RR-normalised features here.
- Intra-patient bootstrap CIs in `classification.json` resample records within a random beat split;
  they are not meaningful and should not be quoted.

### Phase-2 ideas (not done)
- Patient-grouped CV on DS1 for any tuning; never touch DS2 for model selection.
- Simpler, better-regularised baselines (LDA as in de Chazal; RR-only model) to measure what the
  morphology features add; feature ablation.
- Give the CNN the patient median-beat template as a second channel (patient normalisation).
- Stronger RR normalisation (local-window averages), class-balanced sampling vs loss weighting.
- End-to-end evaluation: classify beats found by our own detector.

## 2026-11-29 — phase 2

### Protocol
- All selection by pooled out-of-fold predictions of a 5-fold `StratifiedGroupKFold` over DS1 records
  (folds: `results/phase2/phase2.json` → `folds_records`). DS2 evaluated once at the end.
  Ablation rows are also shown on DS2, labelled "for information".
- CIs: 1,000 bootstrap resamples of DS2 *patients*; paired differences use the same draws.

### What happened (`results/phase2/log.txt`, `ablation.csv`)
- Absolute RR features are useless across patients (CV macro-F1 ~0.31); ratios to the patient's
  own mean/local RR give ~0.45.
- Per-patient centring (subtract the record's median from each feature) is the biggest lever:
  CV 0.48 → 0.55 for both LDA and GBM.
- GBM: full inverse-frequency weights (p = 1) + OOF-tuned thresholds + heavy regularisation
  (7 leaves, min 500 samples/leaf) gave the best CV (0.599) and CV S-Se 0.74.
- Final DS2: selected GBM macro-F1 0.605 [0.51, 0.66] vs phase-1 0.515; S-Se 13.6 % → 43.4 %
  (paired +0.298 [+0.07, +0.35]); macro-F1 paired gain +0.091 [−0.05, +0.17] includes 0.
  S PPV 29.9 %, F PPV 12.3 % (many N → S/F false alarms).
- Selected LDA (best CV score of all, 0.596) did not improve on DS2 (0.512). Some *unselected*
  GBM configs scored higher on DS2 (0.675); I did not switch to them (that would be test-set selection).
- F: 372/414 DS1 F beats are record 208, 362/388 DS2 F beats are record 213.

### Bugs / caveats found
- `HistGradientBoostingClassifier` defaults to early stopping on a *random 10 % of training beats*
  when n > 10,000 — an intra-patient inner split. Does not touch DS2, but biases training toward
  patient-specific fits. Not fixed yet (phase 3: `early_stopping=False` or grouped validation).
- Phase-2 rerun of the phase-1 GBM gives 0.515 instead of 0.514 (features read from a float32 cache).
- CNN parameter count was stated as ~40k in phase 1; it is 30,725 (fixed in README/docstring).
- The bootstrap CI for S sensitivity is very wide because record 232 holds 1,382/1,837 DS2 S beats.

### Template note
- No changes to the shared templates. The one-pager has some empty space at the bottom; adding a
  second figure after `#columns` pushed the non-breakable Core-math band onto page 2.
- CNN with a second, patient-normalised channel (beat − patient median beat; one variant fixed in
  advance, no tuning): DS2 macro-F1 0.528 ± 0.012 (3 seeds) vs 0.454 in phase 1. V PPV 50.6 % → 88.1 %,
  but S sensitivity stays ~14 % (`results/phase2/cnn_template.json`).

## 2026-11-30 — early-stopping leak fixed
- `HistGradientBoostingClassifier(early_stopping="auto")` holds out a random 10 % of training beats
  (intra-patient) when n > 10,000. Set `early_stopping=False` in `run_classification.py` (GBM rows
  rerun with `--gbm-only`; CNN runs kept) and `run_phase2.py` (full rerun).
- Phase 1: inter GBM 0.514 (unchanged to 3 dp), S Se 13.9 % → 11.5 %; intra 0.943 → 0.948.
- Phase 2 selection changed: GBM now "rr_norm + morph centred", p = 0, tuned thresholds, default
  hyperparameters (stage C regularisation no longer helps in CV). DS2: macro-F1 0.649 [0.53, 0.67],
  S Se 31.7 % [27, 69] (was 43.4 % with the leak), paired ΔS-Se +0.201 [+0.03, +0.25], Δmacro-F1
  +0.136 [−0.01, +0.17] (still includes 0). S PPV 36.3 %, F Se 25.8 % / PPV 52.1 %.
- LDA and CNN results are unaffected (no early stopping involved).
- One-pager: filled the bottom space with a Pan-Tompkins strip + DS2 confusion matrix
  (`experiments/make_onepager_strip.py`); shortened Measured-table labels so it fits on one page.
