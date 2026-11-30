// One-pager for ecg-arrhythmia. Compile from the repo root (after python report/make_tables.py):
//   ..\_tools\.venv\Scripts\python -c "import typst; typst.compile('onepager/onepager.typ', output='onepager/ecg-arrhythmia-onepager.pdf', root='..')"
// Every number below comes from results/ via report/tables.typ.
#import "../../_templates/onepager.typ": *
#import "../report/tables.typ": *

#show: onepager.with(
  name: "ecg-arrhythmia",
  subtitle: "Heartbeat Classification on Unseen Patients",
  role: "Solo project",
  focus: ("Digital filter design", "QRS detection (Pan-Tompkins)", "AAMI EC57 evaluation", "Inter-patient generalisation"),
  tools: ("Python", "SciPy", "NumPy", "scikit-learn", "PyTorch", "wfdb", "pytest", "Typst"),
  repo: "https://github.com/SarthakNarang123/ecg-arrhythmia",
)

#figure(image("../results/figures/signal_chain.png", width: 100%),
  caption: [Signal chain: zero-phase front end and classifiers (top), Pan-Tompkins detector written from the 1985 paper (bottom).])

#columns(2, gutter: 14pt)[
  #op-section("Concept")[
    A Holter ECG holds about 100,000 beats a day; software must find each beat and label it N, S, V,
    F or Q (AAMI EC57). On MIT-BIH, models are usually tested on a _random_ split of beats, so the
    same patients sit on both sides. I built the pipeline from the signal up and tested it on
    *22 patients never seen in training* (de Chazal DS1/DS2), making every tuning choice by
    patient-grouped cross-validation on the training patients only.
  ]

  #op-section("Technical approach")[
    Front end: 200 + 600 ms median baseline removal, 60 Hz IIR notch (Q = 30), 0.5-40 Hz Butterworth
    in second-order sections, all forward-backward (zero phase, $|H|^2$). Detector: 5-15 Hz
    band-pass, 5-point derivative, squaring, 150 ms integration, dual adaptive thresholds,
    T-wave slope test, search-back. Classifiers: LDA, gradient boosting on 36 RR + morphology
    features, and a 31k-parameter 1D CNN. Phase 2 adds per-patient feature centring,
    class weighting, threshold tuning and patient-bootstrap CIs.
  ]

  #op-section("Findings")[
    The random split inflates macro-F1 from #inter-gbm-f1 to #intra-gbm-f1. On new patients,
    V beats transfer but S beats (normal-looking QRS, only early) do not. Centring
    features on each patient's median beat was the biggest lever; S sensitivity rose from
    #phase1_gbm-ses to #gbm_selected-ses, but S PPV stays #gbm_selected-ppvs, and with 22 test
    patients the macro-F1 gain (#d-gbm-f1) is not statistically clear.
  ]

  #colbreak()

  #op-section("Measured")[
    #measured(columns: (1fr, auto), align: (left, right),
      header: ("Result (real MIT-BIH data)", "Value"),
      [Front end at 60 Hz / 10 Hz], [#casc60 / #casc10 dB],
      [Pan-Tompkins Se / PPV (48 rec.)], [#pt-se / #pt-ppv],
      [GBM, random beat split], [#intra-gbm-f1],
      [GBM, unseen patients, phase 1], [#phase1_gbm-f1],
      [1D CNN, unseen, phase 1 (3 seeds)], [#cnn-inter-f1],
      [GBM, unseen, CV-selected], [#gbm_selected-f1],
      [S sensitivity, phase 1], [#phase1_gbm-ses],
      [S sensitivity, CV-selected], [#gbm_selected-ses],
      [Paired Δ S sensitivity], [#d-gbm-ses],
    )
    #text(7.6pt, fill: op-muted)[Rows 3-6: macro-F1 over N, S, V, F. Brackets: 95 % CI from resampling test patients.]
  ]

  #figure(image("../results/figures/phase2_final_bars.png", width: 100%),
    caption: [Ablation on unseen patients (DS2) with 95 % patient-bootstrap CIs. Every configuration was chosen by DS1 cross-validation; the ablation over 9 feature sets, 2 models, class weighting and thresholds is in the report.])
]

#figure(image("../results/figures/onepager_strip.png", width: 100%),
  caption: [Pan-Tompkins on record 119 (detections vs. reference, threshold on the integrated signal) and the DS2 confusion matrix (row %) of the CV-selected GBM.])
#core-math(
  ($ H_"eff" = H H^* = |H(e^(j omega))|^2 $, [forward-backward filtering: zero phase (`filters.py`)]),
  ($ "SPK" arrow.l 1/8 "PEAK" + 7/8 "SPK" $, [adaptive threshold level (`pan_tompkins.py`)]),
  ($ tilde(x)_i = x_i - "med"_(j in "patient") x_j $, [per-patient feature centring (`features.py`)]),
  ($ "Se" = "TP"/("TP"+"FN"), "PPV" = "TP"/("TP"+"FP") $, [EC57 metrics, 150 ms match (`detection.py`)]),
)
#v(-2pt)
#demonstrates[signal-processing design justified by measured responses, a classic detector built from
the paper, and an evaluation that refuses the leaky split: tuning only on training patients and
reporting patient-level confidence intervals, including where the method still fails.]
