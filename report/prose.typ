// Result-dependent prose for report.typ. Numbers come from tables.typ (generated from results/).
#import "../../_templates/report.typ": note, result-table
#import "tables.typ": *

#let abstract-text = [
  This report describes `ecg-arrhythmia`, a heartbeat-classification pipeline for the MIT-BIH
  Arrhythmia Database that I built from the signal up. A zero-phase front end (two-stage median
  baseline removal, a 60 Hz notch and a 0.5-40 Hz Butterworth band-pass) is designed and its
  responses measured: #casc60 dB at the power-line frequency and #casc10 dB in the QRS band. A
  Pan-Tompkins QRS detector, implemented from the 1985 paper including search-back and T-wave
  rejection, finds #pt-se of the #pt-nbeats annotated beats with #pt-ppv positive predictivity
  over all 48 records. Beats are grouped into the five AAMI EC57 classes and classified with
  linear discriminants, gradient boosting and a small 1D CNN. The main finding concerns
  evaluation. Tested on a random split of beats, gradient boosting reaches macro-F1
  #intra-gbm-f1; tested on 22 patients it has never seen (the de Chazal DS1/DS2 split) it reaches
  #inter-gbm-f1 and recognises only #s-se-inter of supraventricular (S) beats. In phase 2, every
  choice is made by patient-grouped cross-validation on the training patients only. Centring
  features on each patient's own median beat is the largest single improvement, and the
  selected model reaches macro-F1 #gbm_selected-f1 on the test patients, with S sensitivity rising
  from #phase1_gbm-ses to #gbm_selected-ses (paired difference #d-gbm-ses, 95 % patient-bootstrap
  intervals). The macro-F1 gain (#d-gbm-f1) is not statistically clear with 22 test patients, and
  S positive predictivity stays low (#gbm_selected-ppvs).
]

#let phase2-summary = [It partly succeeds: S sensitivity on unseen patients roughly triples, but
  most S beats are still missed, false S alarms remain common, and the confidence intervals
  reflect how few patients carry the rare classes.]

#let phase2-body = [
== Stage A: which features transfer?

@tab-stagea and @fig-abl compare feature blocks with both models, at fixed class weighting
($p = 0.5$) and without threshold tuning. Selection uses only the CV column.

#figure(image("../results/figures/phase2_ablation.png", width: 100%),
  caption: [Feature-set ablation. Left: pooled out-of-fold macro-F1 of the patient-grouped 5-fold
  CV on DS1, the only quantity used for selection. Right: the same configurations trained on all
  of DS1 and tested on DS2, for information. Source: `results/phase2/ablation.csv`.]) <fig-abl>

#stagea-table

Four observations:

- *Absolute RR intervals do not transfer* (CV macro-F1 about 0.31 for both models). Replacing them by
  ratios to the patient's own mean and local RR (`rr_norm`) raises CV macro-F1 to 0.44-0.45, about as
  much as the whole morphology block achieves on its own (0.39-0.44). This confirms the physiological argument of @sec-aami: what
  marks a premature beat is being early _for this patient_.
- *RR alone is not enough.* Without morphology, V beats are hard to separate from S beats
  (both are premature), and the RR-only rows are also the weakest on DS2.
- *Per-patient centring is the largest lever.* Subtracting each record's median from the
  morphology features ("centred") raises CV macro-F1 from 0.48 to about 0.55 for both models.
  A centred feature measures how a beat differs from _this patient's_ usual beat, which removes
  much of the between-patient variation in electrode placement and QRS shape that the model would
  otherwise have to learn from 22 people.
- *Keeping both raw and centred features helps LDA but hurts GBM* in CV: the boosted trees use
  the raw columns to identify training patients again.

The CV-best feature sets were "all + centred" for LDA and "rr_norm + morph centred" for GBM.

== Stage B: class weighting and decision thresholds

#stageb-table

For each model's CV-best feature set, @tab-stageb varies the class-weight power $p$ and
optionally tunes decision thresholds: per-class multipliers on the predicted probabilities,
chosen by coordinate ascent to maximise macro-F1 of the _out-of-fold_ DS1 predictions
(`ecgarr.tuning.tune_class_scales`). Multiplying class probabilities by constants is the same as
changing the class priors in Bayes' rule, so this moves the decision boundaries without
retraining. For GBM, full inverse-frequency weighting ($p = 1$) raises CV S sensitivity (from 0.36 to 0.44),
and tuned thresholds raise it further at every $p$. The best CV macro-F1 (0.572) came from
unweighted training ($p = 0$) with tuned thresholds: here the threshold multipliers do the
re-balancing after training instead of the loss weights during it. For LDA, the best CV score
came from $p = 0.5$ with tuned thresholds.

== Stage C: regularising the boosted trees

#stagec-table

The default GBM (31 leaves, 300 rounds) can fit patient-specific detail, so @tab-stagec tries
stronger regularisation (fewer rounds, fewer leaves, at least 200-500 beats per leaf). None of
these settings beat the default in CV macro-F1 (0.549-0.568 against 0.572), so the default
hyperparameters were kept. (In a first run of phase 2, before the early-stopping fix described in
@sec-failures, the most regularised setting had won; with the fix that advantage disappeared.)

== Final evaluation on DS2

#selected-hp-table

#final-table

@tab-final gives the selected configurations, trained on all of DS1 and evaluated once on DS2,
with patient-bootstrap intervals; @fig-conf2 shows the confusion matrix of the selected GBM. The
honest reading is:

- *S sensitivity does improve.* It rises from #phase1_gbm-ses to #gbm_selected-ses. The paired
  bootstrap difference is #d-gbm-ses, so the improvement holds across resamplings of the test
  patients.
- *Most S beats are still missed, and false alarms remain.* S PPV is #gbm_selected-ppvs: 992
  normal beats are called S, while 1,192 S beats are still called N (@fig-conf2). F sensitivity
  rises from essentially zero to #gbm_selected-sef, with about half of the F predictions correct
  (F PPV 52.1 %).
- *Macro-F1 improves from #phase1_gbm-f1 to #gbm_selected-f1*, but the paired difference
  #d-gbm-f1 just includes zero: with 22 test patients the overall gain is not statistically clear.
- *The S-sensitivity interval is very wide*, because one record (232) holds three-quarters of DS2's
  S beats; a bootstrap draw with or without that patient changes the answer a lot.
- *The selected LDA gives no gain* (#lda_selected-f1, paired difference #d-lda-f1). Its CV score was
  the best of all (#sel-lda-cv), which did not carry over to DS2.
- *The CNN with a patient-normalised input channel* (the same idea as centring, given to the
  network as a second channel, beat minus patient median beat; a single variant fixed in advance)
  reaches #cnn2-f1 over three seeds, with median-seed S sensitivity #cnn2-ses, against
  #cnn-inter-f1 for the phase-1 CNN. The patient channel mostly fixes the CNN's V false alarms
  (median-seed V PPV rises from #cnn-v-ppv to 88.1 %, `results/phase2/cnn_template.json`), but S
  sensitivity stays near the phase-1 level: the network still has no strong cue for S beats.

#figure(image("../results/figures/confusion_phase2_best.png", width: 52%),
  caption: [Confusion matrix of the CV-selected GBM on DS2. Source: `results/phase2/phase2.json`.]) <fig-conf2>

#note[*Selection is noisy with 22 patients.* Some configurations that were _not_ selected scored
higher on DS2 than the selected one (e.g. GBM with $p = 1$ and no threshold tuning,
@tab-stageb). Picking them now would be choosing on the test set. The gap
between CV and DS2 scores, in both directions, is itself a result: model selection on so few
patients carries an uncertainty comparable to the effects being selected.]
]

#let failure-body = [
== Supraventricular beats

S beats are the core failure. They are conducted through the normal ventricular pathway, so
their QRS complex is essentially normal (@fig-classes), and the evidence is in timing and in the
P wave. Three things work against the classifier:

+ *Few training patients.* The 944 S beats in DS1 come mainly from six records (209: 383, 201:
  128, 207: 107, 118: 96, 220: 94, 223: 73; `results/class_counts_per_record.json`). Whatever
  morphology the model associates with S is mostly that of a handful of people.
+ *Prematurity is relative and sometimes weak.* An S beat that arrives only slightly early, or
  during an irregular rhythm where "the patient's usual RR" is ill-defined, looks like an N beat
  in every feature here. Conversely, sinus arrhythmia makes normal beats look early, which is a
  plausible source of the 992 N→S false alarms.
+ *No explicit P-wave features.* The window includes the P wave, but only as raw samples; nothing
  measures whether a P wave is present, abnormal or early.

Per-patient centring reduces the model's ability to memorise training patients and lets it
compare each beat with the same patient's usual beat, which is why it helps. It adds no
information about atrial activity, which is why most S beats are still missed.

== Fusion beats

F is a degenerate case for this split: 372 of the 414 F beats in DS1 come from record 208 and
362 of the 388 F beats in DS2 come from record 213. Training on one patient's fusion beats and
testing on another's is a test of transfer between two people. The selected model finds about
a quarter of the F beats in DS2, and about half of its F predictions are correct.

== Ventricular beats and the CNN

V beats transfer well in every model with morphology features (sensitivity near 90 %), because
a wide, abnormally shaped QRS is characteristic in everyone. The phase-1 CNN's failure was
low V _PPV_: it called many N beats of unfamiliar patients V, i.e. it treated an unfamiliar
normal shape as abnormal. This is the same patient-memorisation problem in another form.

== A leak inside the training procedure (found and fixed)

`HistGradientBoostingClassifier` enables early stopping by default for more than 10,000 samples,
holding out a _random_ 10 % of the training beats to decide when to stop. That inner split is
intra-patient, so the number of boosting rounds was being chosen on beats from training
patients. It never touched DS2, but it biased the GBM toward patient-specific fits and made the
cross-validation scores used for selection slightly optimistic. I found it after the first
phase-2 run, disabled early stopping everywhere (`early_stopping=False`, always 300 rounds) and
reran every GBM experiment. The selection changed (default trees instead of heavily regularised
ones, unweighted training with tuned thresholds instead of full weighting) and the S-sensitivity
gain shrank: the first run had reported 43.4 % S sensitivity for its selected model; the corrected
run gives #gbm_selected-ses. All numbers in this report are from the corrected run.
]

#let conclusion-phase2 = [Phase 2 shows that the gap can be narrowed using only the training
  patients for every decision: patient-relative features and tuned decision thresholds raised S
  sensitivity on unseen patients from #phase1_gbm-ses to #gbm_selected-ses, while also showing,
  through wide patient-level intervals, how little 22 test patients can establish. Better S
  detection will need information the current features do not measure, above all the P wave.]
