# ecg-arrhythmia

Heartbeat classification on the MIT-BIH Arrhythmia Database, built signal-processing first:
a justified filter front end, a **Pan-Tompkins QRS detector implemented from the 1985 paper**,
AAMI EC57 beat classes, and an honest **inter-patient** evaluation (de Chazal et al. 2004
DS1/DS2) comparing a 1D CNN against a feature-based gradient-boosting baseline.

All numbers below are measured on real MIT-BIH data by the scripts in `experiments/`
and stored in `results/`.

## Results (phase 1)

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
| **Inter-patient** DS1 → DS2 (unseen patients) | **0.514** (95 % CI 0.47–0.58)* | 0.454 ± 0.012 |
| Intra-patient, random 80/20 beat split | 0.943 | 0.908 ± 0.005 |

\* CI from resampling DS2 *patients* with replacement (1,000 bootstrap draws).

The intra-patient split nearly doubles macro-F1: beats from the same patient land in both train and
test, so the model is graded on patients it has already seen. On unseen patients, V beats transfer
well (GBM Se 93.4 %, PPV 90.7 %), but **S beats do not** (GBM Se 13.9 %) and **F beats are never
recognised**. These phase-1 numbers are well below the best published inter-patient results;
see [`docs/notes.md`](docs/notes.md) for the analysis and the phase-2 plan.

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
   a ~40k-parameter 1D CNN with RR features fused after pooling (`ecgarr.cnn`). Both use
   square-root inverse-frequency class weights.
5. **Metrics** (`ecgarr.metrics`): per-class Se/PPV, macro-F1, confusion matrices, patient bootstrap.

## How to run

```bash
python -m venv --system-site-packages .venv && .venv/Scripts/pip install -r requirements.txt -e .
python scripts/download_data.py          # ~90 MB into data/mitdb (not committed)
python -m pytest -q                      # 9 tests, synthetic data, ~20 s
python experiments/run_detection.py      # ~2 min
python experiments/run_classification.py # ~1 h on an 8-thread CPU (6 CNN trainings)
```

## Repo map

```
src/ecgarr/     library: data, aami, filters, pan_tompkins, detection, beats, features, cnn, metrics
experiments/    scripts that produce every number in results/
results/        json/csv outputs and figures
tests/          pytest unit tests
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
