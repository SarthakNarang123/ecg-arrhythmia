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
