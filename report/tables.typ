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
  [GBM, inter-patient], [0.514 [0.47, 0.59]], [97.8 / 95.6], [11.5 / 24.9], [94.9 / 90.5], [0.3 / 0.6],
  [CNN, inter-patient (median seed)], [0.454 ± 0.012], [89.5 / 96.6], [17.7 / 30.6], [94.7 / 50.6], [0.8 / 0.2],
  [GBM, intra-patient], [0.948], [99.8 / 99.7], [92.8 / 95.2], [98.9 / 98.4], [85.6 / 87.8],
  [CNN, intra-patient (median seed)], [0.908 ± 0.005], [99.1 / 99.6], [90.5 / 84.7], [97.9 / 95.9], [86.9 / 75.1],
), caption: [Phase-1 results. Macro-F1 over N, S, V, F: GBM with 95 % patient-bootstrap CI; CNN as mean ± sd over 3 seeds. Per-class columns: Se / PPV in % (CNN rows: median seed). Source: `results/classification.json`.]) <tab-phase1>]
#let final-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto), align: (left, right, right, right, right, right), header: ([Configuration], [Macro-F1], [S Se], [S PPV], [V Se / PPV], [F Se],),
  [Phase-1 GBM (all features)], [0.514 [0.47, 0.59]], [11.5 % [4, 53]], [24.9 %], [94.9 / 90.5], [0.3],
  [GBM, RR features only], [0.351 [0.29, 0.41]], [5.9 % [1, 53]], [3.8 %], [48.1 / 37.4], [0.0],
  [LDA, selected by DS1 CV], [0.512 [0.44, 0.59]], [14.0 % [2, 72]], [29.5 %], [93.7 / 85.5], [0.5],
  [GBM, selected by DS1 CV], [0.649 [0.53, 0.67]], [31.7 % [27, 69]], [36.3 %], [97.2 / 91.8], [25.8],
  [CNN + patient channel (3 seeds)], [0.528 ± 0.012], [14.4 % [3, 66] †], [], [], [],
), caption: [DS2 (unseen patients) results of the phase-2 configurations, 95 % patient-bootstrap CIs in brackets. V column: Se / PPV in %. † median seed. Source: `results/phase2/phase2.json`, `results/phase2/cnn_template.json`.]) <tab-final>]
#let stagea-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto, auto), align: (left, left, right, center, right, right, right, right), header: ([Model], [Features], [p], [Tuned], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [LDA], [rr_abs], [0.5], [no], [0.319], [0.130], [0.236], [0.000],
  [GBM], [rr_abs], [0.5], [no], [0.305], [0.064], [0.356], [0.062],
  [LDA], [rr_norm], [0.5], [no], [0.453], [0.144], [0.413], [0.004],
  [GBM], [rr_norm], [0.5], [no], [0.435], [0.208], [0.443], [0.207],
  [LDA], [rr_all], [0.5], [no], [0.413], [0.035], [0.421], [0.002],
  [GBM], [rr_all], [0.5], [no], [0.318], [0.056], [0.351], [0.059],
  [LDA], [morph], [0.5], [no], [0.390], [0.020], [0.439], [0.010],
  [GBM], [morph], [0.5], [no], [0.438], [0.026], [0.471], [0.021],
  [LDA], [all (phase 1)], [0.5], [no], [0.476], [0.123], [0.536], [0.248],
  [GBM], [all (phase 1)], [0.5], [no], [0.480], [0.162], [0.514], [0.115],
  [LDA], [all centred], [0.5], [no], [0.545], [0.133], [0.512], [0.157],
  [GBM], [all centred], [0.5], [no], [0.546], [0.345], [0.635], [0.128],
  [LDA], [all + centred], [0.5], [no], [0.563], [0.124], [0.512], [0.156],
  [GBM], [all + centred], [0.5], [no], [0.509], [0.185], [0.521], [0.118],
  [LDA], [rr_norm + morph centred], [0.5], [no], [0.550], [0.146], [0.540], [0.265],
  [GBM], [rr_norm + morph centred], [0.5], [no], [0.554], [0.356], [0.669], [0.309],
  [LDA], [rr_all + morph centred], [0.5], [no], [0.539], [0.117], [0.538], [0.246],
  [GBM], [rr_all + morph centred], [0.5], [no], [0.512], [0.272], [0.547], [0.254],
), caption: [Stage A, feature-block ablation (class-weight power 0.5, no threshold tuning). CV = pooled out-of-fold on DS1 (used for selection); DS2 shown for information. Source: `results/phase2/ablation.csv`.]) <tab-stagea>]
#let stageb-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto, auto, auto), align: (left, left, right, center, right, right, right, right), header: ([Model], [Features], [p], [Tuned], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [LDA], [all + centred], [0.0], [no], [0.533], [0.097], [0.515], [0.160],
  [LDA], [all + centred], [0.0], [yes], [0.562], [0.147], [0.526], [0.235],
  [LDA], [all + centred], [0.5], [no], [0.563], [0.124], [0.512], [0.156],
  [LDA], [all + centred], [0.5], [yes], [0.596], [0.117], [0.512], [0.140],
  [LDA], [all + centred], [1.0], [no], [0.497], [0.122], [0.470], [0.137],
  [LDA], [all + centred], [1.0], [yes], [0.523], [0.077], [0.474], [0.051],
  [GBM], [rr_norm + morph centred], [0.0], [no], [0.553], [0.322], [0.633], [0.210],
  [GBM], [rr_norm + morph centred], [0.0], [yes], [0.572], [0.474], [0.649], [0.317],
  [GBM], [rr_norm + morph centred], [0.5], [no], [0.554], [0.356], [0.669], [0.309],
  [GBM], [rr_norm + morph centred], [0.5], [yes], [0.560], [0.394], [0.656], [0.345],
  [GBM], [rr_norm + morph centred], [1.0], [no], [0.563], [0.443], [0.674], [0.377],
  [GBM], [rr_norm + morph centred], [1.0], [yes], [0.569], [0.513], [0.668], [0.443],
), caption: [Stage B, class-weight power p and post-hoc threshold tuning, on each model's CV-best feature set. Source: `results/phase2/ablation.csv`.]) <tab-stageb>]
#let stagec-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto), align: (left, right, right, right, right), header: ([Overrides], [CV F1], [CV S Se], [DS2 F1], [DS2 S Se],),
  [{max_iter: 100, min_samples_leaf: 20}], [0.568], [0.461], [0.634], [0.280],
  [{max_iter: 100, min_samples_leaf: 200}], [0.559], [0.469], [0.672], [0.371],
  [{max_iter: 300, min_samples_leaf: 200}], [0.561], [0.467], [0.670], [0.388],
  [{max_iter: 300, max_leaf_nodes: 15, min_samples_leaf: 200}], [0.560], [0.486], [0.665], [0.354],
  [{max_iter: 100, max_leaf_nodes: 7, min_samples_leaf: 500, learning_rate: 0.05}], [0.549], [0.326], [0.646], [0.196],
), caption: [Stage C, GBM hyperparameters (others as phase 1). Source: `results/phase2/ablation.csv`.]) <tab-stagec>]
#let selected-hp-table = [#figure(result-table(columns: (auto, auto, auto, auto, auto, auto), align: (left, left, right, center, left, right), header: ([Model], [Features], [Weight power p], [Thresholds tuned], [S, V, F scales], [CV macro-F1],),
  [LDA], [all + centred], [0.5], [yes], [0.63, 5, 16], [0.596],
  [GBM], [rr_norm + morph centred], [0.0], [yes], [8, 8, 2], [0.572],
), caption: [Configurations selected by DS1 cross-validation. Scales: multipliers on the S, V, F probabilities.]) <tab-selected>]
#let gbm-hp = "{}"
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
#let intra-gbm-f1 = "0.948"
#let intra-cnn-f1 = "0.908"
#let cnn-inter-f1 = "0.454"
#let leak-gap = "0.43-0.45"
#let v-se-inter = "94.9 %"
#let v-ppv-inter = "90.5 %"
#let s-se-inter = "11.5 %"
#let cnn-v-ppv = "50.6 %"
#let gbm_selected-f1 = "0.649 [0.53, 0.67]"
#let gbm_selected-ses = "31.7 % [27, 69]"
#let gbm_selected-sef = "25.8 % [0, 27]"
#let gbm_selected-sev = "97.2 % [92, 99]"
#let gbm_selected-ppvs = "36.3 %"
#let phase1_gbm-f1 = "0.514 [0.47, 0.59]"
#let phase1_gbm-ses = "11.5 % [4, 53]"
#let phase1_gbm-sef = "0.3 % [0, 16]"
#let phase1_gbm-sev = "94.9 % [88, 98]"
#let phase1_gbm-ppvs = "24.9 %"
#let lda_selected-f1 = "0.512 [0.44, 0.59]"
#let lda_selected-ses = "14.0 % [2, 72]"
#let lda_selected-sef = "0.5 % [0, 18]"
#let lda_selected-sev = "93.7 % [86, 97]"
#let lda_selected-ppvs = "29.5 %"
#let gbm_rr_only-f1 = "0.351 [0.29, 0.41]"
#let gbm_rr_only-ses = "5.9 % [1, 53]"
#let gbm_rr_only-sef = "0.0 % [0, 0]"
#let gbm_rr_only-sev = "48.1 % [18, 80]"
#let gbm_rr_only-ppvs = "3.8 %"
#let d-gbm-f1 = "+0.136 [-0.01, +0.17]"
#let d-gbm-ses = "+0.201 [+0.03, +0.25]"
#let d-lda-f1 = "-0.002 [-0.06, +0.04]"
#let d-lda-ses = "+0.025 [-0.29, +0.32]"
#let sel-lda-features = "all + centred"
#let sel-lda-power = "0.5"
#let sel-lda-tuned = "yes"
#let sel-lda-cv = "0.596"
#let sel-lda-scales = "0.63, 5, 16"
#let sel-gbm-features = "rr_norm + morph centred"
#let sel-gbm-power = "0.0"
#let sel-gbm-tuned = "yes"
#let sel-gbm-cv = "0.572"
#let sel-gbm-scales = "8, 8, 2"
#let cnn2-f1 = "0.528 ± 0.012"
#let cnn2-ses = "14.4 % [3, 66]"
#let cnn2-f1-ci = "0.525 [0.47, 0.57]"
