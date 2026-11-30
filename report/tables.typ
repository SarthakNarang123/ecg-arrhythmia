#import "../../_templates/report.typ": result-table
#let filter-table = [#figure(result-table(columns: (auto, auto), align: (left, right), header: ([Response], [Value],),
  [Band-pass alone at 60 Hz], [-17.5 dB],
  [Band-pass + notch at 60 Hz], [-90.9 dB],
  [Band-pass + notch at 0.1 Hz], [-60.8 dB],
  [Band-pass + notch at 10 Hz], [-0.01 dB],
  [Peak of Pan-Tompkins band-pass × derivative], [11.7 Hz],
), caption: [Measured effective (forward-backward) attenuation of the front end. Source: `results/detection.json`.]) <tab-filters>]
#let detect-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right, right), header: ([Variant], [TP], [FN], [FP], [Se], [PPV], [F1],),
  [Paper decision rules], [109,232], [262], [1,463], [99.76 %], [98.68 %], [99.22 %],
  [Without irregular-RR halving], [109,054], [440], [669], [99.60 %], [99.39 %], [99.49 %],
), caption: [Pan-Tompkins on all 48 MIT-BIH records, 150 ms matching window. Source: `results/detection.json`.]) <tab-detect>]
#let worst-records-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto), align: (left, right, right, right, right), header: ([Record], [FN (paper)], [FP (paper)], [FN (no halving)], [FP (no halving)],),
  [108], [26], [763], [11], [186],
  [207], [1], [459], [7], [381],
  [105], [4], [76], [8], [43],
  [203], [30], [44], [89], [13],
  [222], [11], [59], [31], [6],
  [201], [49], [0], [62], [0],
), caption: [The six records with the most detection errors (FN + FP) under the paper's rules. Source: `results/detection_per_record.csv`.]) <tab-worst>]
#let counts-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right, right), header: ([Set], [N], [S], [V], [F], [Q], [Total],),
  [DS1 (train)], [45,848], [944], [3,788], [414], [8], [51,002],
  [DS2 (test)], [44,240], [1,837], [3,220], [388], [7], [49,692],
), caption: [Beats per AAMI class in the inter-patient sets (after edge trimming). Source: `results/classification.json`.]) <tab-counts>]
#let phase1-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right), header: ([Model, protocol], [Macro-F1], [N], [S], [V], [F],),
  [GBM, inter-patient], [0.514 [0.47, 0.58]], [97.6 / 95.5], [13.9 / 22.3], [93.4 / 90.7], [0.0 / 0.0],
  [CNN, inter-patient (median seed)], [0.454 ± 0.012], [89.5 / 96.6], [17.7 / 30.6], [94.7 / 50.6], [0.8 / 0.2],
  [GBM, intra-patient], [0.943], [99.7 / 99.7], [93.0 / 94.5], [98.8 / 97.9], [85.6 / 85.1],
  [CNN, intra-patient (median seed)], [0.908 ± 0.005], [99.1 / 99.6], [90.5 / 84.7], [97.9 / 95.9], [86.9 / 75.1],
), caption: [Phase-1 results. Macro-F1 over N, S, V, F: GBM with 95 % patient-bootstrap CI; CNN as mean ± sd over 3 seeds. Per-class columns: Se / PPV in % (CNN rows: median seed). Source: `results/classification.json`.]) <tab-phase1>]
#let final-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right), header: ([Configuration], [Macro-F1], [S Se], [S PPV], [V Se / PPV], [F Se],),
  [Phase-1 GBM (all features)], [0.515 [0.48, 0.59]], [13.6 % [3, 59]], [22.7 %], [93.4 / 90.2], [0.3],
  [GBM, RR features only], [0.343 [0.29, 0.40]], [5.8 % [1, 51]], [3.2 %], [46.5 / 33.9], [0.3],
  [LDA, selected by DS1 CV], [0.512 [0.44, 0.59]], [14.0 % [2, 72]], [29.5 %], [93.7 / 85.5], [0.5],
  [GBM, selected by DS1 CV], [0.605 [0.51, 0.66]], [43.4 % [38, 76]], [29.9 %], [87.7 / 96.2], [54.1],
  [CNN + patient channel (3 seeds)], [0.528 ± 0.012], [14.4 % [3, 66] †], [], [], [],
), caption: [DS2 (unseen patients) results of the phase-2 configurations, 95 % patient-bootstrap CIs in brackets. V column: Se / PPV in %. † median seed. Source: `results/phase2/phase2.json`, `results/phase2/cnn_template.json`.]) <tab-final>]
#let stagea-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto, auto), align: (left, left, right, center, right, right, right, right), header: ([Model], [Features], [p], [Tuned], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [LDA], [rr_abs], [0.5], [no], [0.319], [0.130], [0.236], [0.000],
  [GBM], [rr_abs], [0.5], [no], [0.313], [0.076], [0.343], [0.071],
  [LDA], [rr_norm], [0.5], [no], [0.453], [0.144], [0.413], [0.004],
  [GBM], [rr_norm], [0.5], [no], [0.455], [0.333], [0.425], [0.210],
  [LDA], [rr_all], [0.5], [no], [0.413], [0.035], [0.421], [0.002],
  [GBM], [rr_all], [0.5], [no], [0.333], [0.078], [0.343], [0.058],
  [LDA], [morph], [0.5], [no], [0.390], [0.020], [0.439], [0.010],
  [GBM], [morph], [0.5], [no], [0.427], [0.029], [0.465], [0.029],
  [LDA], [all (phase 1)], [0.5], [no], [0.476], [0.123], [0.536], [0.248],
  [GBM], [all (phase 1)], [0.5], [no], [0.479], [0.149], [0.515], [0.136],
  [LDA], [all centred], [0.5], [no], [0.545], [0.133], [0.512], [0.157],
  [GBM], [all centred], [0.5], [no], [0.547], [0.371], [0.639], [0.141],
  [LDA], [all + centred], [0.5], [no], [0.563], [0.124], [0.512], [0.156],
  [GBM], [all + centred], [0.5], [no], [0.493], [0.160], [0.521], [0.126],
  [LDA], [rr_norm + morph centred], [0.5], [no], [0.550], [0.146], [0.540], [0.265],
  [GBM], [rr_norm + morph centred], [0.5], [no], [0.552], [0.390], [0.675], [0.371],
  [LDA], [rr_all + morph centred], [0.5], [no], [0.539], [0.117], [0.538], [0.246],
  [GBM], [rr_all + morph centred], [0.5], [no], [0.516], [0.274], [0.551], [0.283],
), caption: [Stage A, feature-block ablation (class-weight power 0.5, no threshold tuning). CV = pooled out-of-fold on DS1 (used for selection); DS2 shown for information. Source: `results/phase2/ablation.csv`.]) <tab-stagea>]
#let stageb-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto, auto), align: (left, left, right, center, right, right, right, right), header: ([Model], [Features], [p], [Tuned], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [LDA], [all + centred], [0.0], [no], [0.533], [0.097], [0.515], [0.160],
  [LDA], [all + centred], [0.0], [yes], [0.562], [0.147], [0.526], [0.235],
  [LDA], [all + centred], [0.5], [no], [0.563], [0.124], [0.512], [0.156],
  [LDA], [all + centred], [0.5], [yes], [0.596], [0.117], [0.512], [0.140],
  [LDA], [all + centred], [1.0], [no], [0.497], [0.122], [0.470], [0.137],
  [LDA], [all + centred], [1.0], [yes], [0.523], [0.077], [0.474], [0.051],
  [GBM], [rr_norm + morph centred], [0.0], [no], [0.567], [0.383], [0.647], [0.192],
  [GBM], [rr_norm + morph centred], [0.0], [yes], [0.570], [0.393], [0.652], [0.191],
  [GBM], [rr_norm + morph centred], [0.5], [no], [0.552], [0.390], [0.675], [0.371],
  [GBM], [rr_norm + morph centred], [0.5], [yes], [0.559], [0.339], [0.661], [0.265],
  [GBM], [rr_norm + morph centred], [1.0], [no], [0.559], [0.622], [0.659], [0.586],
  [GBM], [rr_norm + morph centred], [1.0], [yes], [0.580], [0.489], [0.621], [0.409],
), caption: [Stage B, class-weight power p and post-hoc threshold tuning, on each model's CV-best feature set. Source: `results/phase2/ablation.csv`.]) <tab-stageb>]
#let stagec-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto), align: (left, right, right, right, right), header: ([Overrides], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [{max_iter: 100, min_samples_leaf: 20}], [0.580], [0.489], [0.621], [0.409],
  [{max_iter: 100, min_samples_leaf: 200}], [0.571], [0.711], [0.650], [0.649],
  [{max_iter: 300, min_samples_leaf: 200}], [0.571], [0.711], [0.650], [0.649],
  [{max_iter: 300, max_leaf_nodes: 15, min_samples_leaf: 200}], [0.578], [0.704], [0.652], [0.566],
  [{max_iter: 100, max_leaf_nodes: 7, min_samples_leaf: 500, learning_rate: 0.05}], [0.599], [0.739], [0.605], [0.434],
), caption: [Stage C, GBM hyperparameters (others as phase 1). Source: `results/phase2/ablation.csv`.]) <tab-stagec>]
#let selected-hp-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto), align: (left, left, right, center, left, right), header: ([Model], [Features], [Weight power p], [Thresholds tuned], [S, V, F scales], [CV macro-F1],),
  [LDA], [all + centred], [0.5], [yes], [0.63, 5, 16], [0.596],
  [GBM], [rr_norm + morph centred], [1.0], [yes], [0.25, 0.25, 0.79], [0.599],
), caption: [Configurations selected by DS1 cross-validation. Scales: multipliers on the S, V, F probabilities.]) <tab-selected>]
#let gbm-hp = "{max_iter: 100, max_leaf_nodes: 7, min_samples_leaf: 500, learning_rate: 0.05}"
#let pt-se = "99.76 %"
#let pt-ppv = "98.68 %"
#let pt-nbeats = "109,494"
#let pt-dfn = "178"
#let pt-dfp = "794"
#let pt-peak = "11.7"
#let bp60 = "-17.5"
#let casc60 = "-90.9"
#let casc10 = "-0.01"
#let ds2-s = "1,837"
#let ds2-q = "7"
#let s232 = "1,382"
#let inter-gbm-f1 = "0.514"
#let intra-gbm-f1 = "0.943"
#let intra-cnn-f1 = "0.908"
#let cnn-inter-f1 = "0.454"
#let leak-gap = "0.43-0.45"
#let v-se-inter = "93.4 %"
#let v-ppv-inter = "90.7 %"
#let s-se-inter = "13.9 %"
#let cnn-v-ppv = "50.6 %"
#let gbm_selected-f1 = "0.605 [0.51, 0.66]"
#let gbm_selected-ses = "43.4 % [38, 76]"
#let gbm_selected-sef = "54.1 % [14, 56]"
#let gbm_selected-sev = "87.7 % [70, 95]"
#let gbm_selected-ppvs = "29.9 %"
#let phase1_gbm-f1 = "0.515 [0.48, 0.59]"
#let phase1_gbm-ses = "13.6 % [3, 59]"
#let phase1_gbm-sef = "0.3 % [0, 8]"
#let phase1_gbm-sev = "93.4 % [88, 98]"
#let phase1_gbm-ppvs = "22.7 %"
#let lda_selected-f1 = "0.512 [0.44, 0.59]"
#let lda_selected-ses = "14.0 % [2, 72]"
#let lda_selected-sef = "0.5 % [0, 18]"
#let lda_selected-sev = "93.7 % [86, 97]"
#let lda_selected-ppvs = "29.5 %"
#let gbm_rr_only-f1 = "0.343 [0.29, 0.40]"
#let gbm_rr_only-ses = "5.8 % [1, 51]"
#let gbm_rr_only-sef = "0.3 % [0, 8]"
#let gbm_rr_only-sev = "46.5 % [18, 76]"
#let gbm_rr_only-ppvs = "3.2 %"
#let d-gbm-f1 = "+0.091 [-0.05, +0.17]"
#let d-gbm-ses = "+0.298 [+0.07, +0.35]"
#let d-lda-f1 = "-0.003 [-0.06, +0.04]"
#let d-lda-ses = "+0.004 [-0.36, +0.20]"
#let sel-lda-features = "all + centred"
#let sel-lda-power = "0.5"
#let sel-lda-tuned = "yes"
#let sel-lda-cv = "0.596"
#let sel-lda-scales = "0.63, 5, 16"
#let sel-gbm-features = "rr_norm + morph centred"
#let sel-gbm-power = "1.0"
#let sel-gbm-tuned = "yes"
#let sel-gbm-cv = "0.599"
#let sel-gbm-scales = "0.25, 0.25, 0.79"
#let cnn2-f1 = "0.528 ± 0.012"
#let cnn2-ses = "14.4 % [3, 66]"
#let cnn2-f1-ci = "0.525 [0.47, 0.57]"
