# ecg-arrhythmia

Heartbeat classification on the MIT-BIH Arrhythmia Database, built signal-processing first:
a justified filter front end, a **Pan-Tompkins QRS detector implemented from the 1985 paper**,
AAMI EC57 beat classes, and an honest **inter-patient** evaluation (de Chazal et al. 2004
DS1/DS2) comparing a 1D CNN against a feature-based gradient-boosting baseline.

All numbers below are measured on real MIT-BIH data by the scripts in `experiments/`
and stored in `results/`.

**Technical report (26 pages):** [`report/ecg-arrhythmia-report.pdf`](report/ecg-arrhythmia-report.pdf) ·
**One-pager:** [`onepager/ecg-arrhythmia-onepager.pdf`](onepager/ecg-arrhythmia-onepager.pdf)

## Results

**R-peak detection**, all 48 records, 109,494 reference beats, 150 ms match window
([`results/detection.json`](results/detection.json)):

| Detector variant | Se | PPV | FN | FP |
|---|---|---|---|---|
| Pan-Tompkins, paper logic (threshold halving on irregular RR) | 99.76 % | 98.68 % | 262 | 1,463 |
| Same, without irregular-RR halving | 99.60 % | 99.39 % | 440 | 669 |

Most false positives come from record 207 (ventricular flutter episodes, which are not beat-annotated)
and record 108 (large P waves, noise); see [`results/detection_per_record.csv`](results/detection_per_record.csv).

**Beat classification**, macro-F1 over N, S, V, F ([`results/classification.json`](results/classification.json)):

| Protocol | GBM (RR + morphology) | 1D CNN (3 seeds, mean ± sd) |
|---|---|---|
| **Inter-patient** DS1 → DS2 (unseen patients) | **0.514** (95 % CI 0.47–0.59)* | 0.454 ± 0.012 |
| Intra-patient, random 80/20 beat split | 0.948 | 0.908 ± 0.005 |

\* CI from resampling DS2 *patients* with replacement (1,000 bootstrap draws).

The intra-patient split nearly doubles macro-F1: beats from the same patient land in both train and
test, so the model is graded on patients it has already seen. On unseen patients, V beats transfer
well (GBM Se 94.9 %, PPV 90.5 %), but **S beats do not** (GBM Se 11.5 %) and **F beats are never
recognised**. These phase-1 numbers are well below the best published inter-patient results;
see [`docs/notes.md`](docs/notes.md) and the report for the analysis.

**Phase 2: improving transfer to unseen patients** ([`results/phase2/phase2.json`](results/phase2/phase2.json)).
Every choice (feature set, class weighting, thresholds, hyperparameters) was made by 5-fold
*patient-grouped* cross-validation on DS1 only; DS2 was used once at the end. Brackets: 95 %
patient-bootstrap CIs.

| DS2 (unseen patients) | Macro-F1 | S sensitivity | S PPV |
|---|---|---|---|
| GBM, phase-1 configuration | 0.514 [0.47, 0.59] | 11.5 % [4, 53] | 24.9 % |
| GBM, RR features only | 0.351 [0.29, 0.41] | 5.9 % [1, 54] | 3.8 % |
| LDA, selected by DS1 CV | 0.512 [0.44, 0.59] | 14.0 % [2, 72] | 29.5 % |
| **GBM, selected by DS1 CV** | **0.649 [0.53, 0.67]** | **31.7 % [27, 69]** | 36.3 % |
| 1D CNN + patient-normalised channel (3 seeds; S: median seed) | 0.528 ± 0.012 | 14.4 % [3, 66] | 20.4 % |

The selected model uses patient-normalised RR ratios, morphology features centred on each
patient's median beat, unweighted training and class thresholds tuned on out-of-fold DS1
predictions. S sensitivity improves (paired difference +0.201 [+0.03, +0.25]), but most S beats
are still missed, and the macro-F1 gain (+0.136 [−0.01, +0.17]) is not statistically clear with
22 test patients.

*Correction (2026-11-30):* scikit-learn's gradient boosting by default early-stops on a random
10 % of training beats, an intra-patient split inside training. All GBM results now use
`early_stopping=False`; the first phase-2 run (with the leak) had reported 43.4 % S sensitivity
for its selected model, the corrected value is 31.7 %.

![phase 2](results/figures/phase2_final_bars.png)
![per-class](results/figures/per_class_bars.png)
![pan-tompkins](results/figures/pt_stages.png)

## Pipeline

1. **Front end** (`ecgarr.filters`): two-stage median baseline removal (200 ms, 600 ms) →
   60 Hz IIR notch (Q = 30) → 0.5–40 Hz Butterworth band-pass, all zero-phase.
   Measured: −91 dB at 60 Hz, −61 dB at 0.1 Hz, −0.01 dB at 10 Hz
   ([`results/figures/filter_responses.png`](results/figures/filter_responses.png)).
2. **Detector** (`ecgarr.pan_tompkins`): 5–15 Hz band-pass → 5-point derivative → squaring →
   150 ms moving-window integration → dual adaptive thresholds, 200 ms refractory, T-wave slope
   test, RR-based search-back.
3. **Segmentation** (`ecgarr.beats`): 700 ms window around each annotated R peak (MLII lead),
   per-record amplitude scaling, RR intervals, AAMI mapping N/S/V/F/Q (`ecgarr.aami`).
4. **Models**: `HistGradientBoostingClassifier` on 36 RR + morphology features (`ecgarr.features`);
   a 31k-parameter 1D CNN with RR features fused after pooling (`ecgarr.cnn`). Both use
   square-root inverse-frequency class weights.
5. **Metrics** (`ecgarr.metrics`): per-class Se/PPV, macro-F1, confusion matrices, patient bootstrap.

## How to run

```bash
python -m venv --system-site-packages .venv && .venv/Scripts/pip install -r requirements.txt -e .
python scripts/download_data.py          # ~90 MB into data/mitdb (not committed)
python -m pytest -q                      # 10 tests, synthetic data, ~20 s
python experiments/run_detection.py      # ~2 min
python experiments/run_classification.py # phase 1, ~1 h on an 8-thread CPU (6 CNN trainings)
python experiments/run_phase2.py         # phase 2 CV + ablations, ~35 min on 3 threads
python experiments/run_cnn_phase2.py     # CNN with patient channel, ~45 min on 3 threads
python experiments/make_report_figures.py; cd experiments; python plot_phase2_confusion.py; cd ..
python report/make_tables.py             # then compile with ../_tools/.venv: python report/build.py from ..
```

## Repo map

```
src/ecgarr/     library: data, aami, filters, pan_tompkins, detection, beats, features, cnn, metrics, tuning
experiments/    scripts that produce every number in results/
results/        json/csv outputs and figures
tests/          pytest unit tests
report/         Typst source + PDF of the technical report (tables generated from results/)
onepager/       Typst source + PDF of the one-pager
docs/notes.md   lab notebook: decisions, dead ends, findings
```

## Data and references

- MIT-BIH Arrhythmia Database: Moody & Mark, *IEEE Eng. Med. Biol.* 20(3):45–50, 2001; via PhysioNet
  (Goldberger et al., *Circulation* 101(23):e215–e220, 2000).
- Pan & Tompkins, "A Real-Time QRS Detection Algorithm," *IEEE Trans. Biomed. Eng.* 32(3):230–236, 1985.
- de Chazal, O'Dwyer & Reilly, "Automatic classification of heartbeats using ECG morphology and
  heartbeat interval features," *IEEE Trans. Biomed. Eng.* 51(7):1196–1206, 2004.
- ANSI/AAMI EC57, testing and reporting performance results of cardiac rhythm and ST-segment
  measurement algorithms.

MIT License.
