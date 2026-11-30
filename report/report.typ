// Technical report for ecg-arrhythmia. Compile from the repo root:
//   python report/make_tables.py        (regenerates report/tables.typ from results/)
//   ..\_tools\.venv\Scripts\python -c "import typst; typst.compile('report/report.typ', output='report/ecg-arrhythmia-report.pdf', root='..')"
// Every number in this document comes from a file in results/ (path given next to it).
#import "../../_templates/report.typ": *
#import "tables.typ": *
#import "prose.typ": *

#show: report.with(
  title: "ecg-arrhythmia",
  subtitle: "Heartbeat Classification on MIT-BIH, from Filters to Unseen Patients",
  author: "Sarthak Narang",
  date: "December 2026",
  repo: "https://github.com/SarthakNarang123/ecg-arrhythmia",
  keywords: ("ECG", "digital filters", "Pan-Tompkins", "MIT-BIH", "AAMI EC57", "inter-patient evaluation", "gradient boosting", "1D CNN"),
  abstract: [#abstract-text],
)

= Introduction

An electrocardiogram (ECG) records the electrical activity of the heart from electrodes on the
skin. A 24-hour ambulatory (Holter) recording contains roughly 100,000 heartbeats, far too many
for a cardiologist to read one by one, so automatic analysis has to do two things: find every
beat, and label each beat as normal or as one of several kinds of abnormal (_ectopic_) beat.
Isolated ectopic beats are common and usually harmless, but their frequency and type are
clinically informative, and runs of them can be dangerous.

This project builds that pipeline end to end on the MIT-BIH Arrhythmia Database
@moody2001 @goldberger2000, the standard benchmark for the task, and treats it as an
electrical-engineering problem first:

+ a *filter front end* whose design choices are derived and whose frequency responses are
  measured (@sec-filters);
+ a *QRS detector*, the Pan-Tompkins algorithm @pan1985, implemented from the paper and scored
  against the reference annotations with the standard 150 ms tolerance (@sec-pt);
+ *beat segmentation* and the AAMI EC57 class grouping @aami-ec57 (@sec-aami);
+ two classifiers, a *feature-based* model (RR intervals + morphology, with linear
  discriminants and gradient boosting) and a small *1D convolutional network* (@sec-models);
+ and, most importantly, an *evaluation protocol that tests on patients the model has never
  seen* (@sec-protocol): the inter-patient split of de Chazal et al. @dechazal2004.

The last point is the main message of the report. The same models, scored on a random split of
beats, look excellent (macro-F1 #intra-gbm-f1 for gradient boosting); scored on new patients they
are mediocre (#inter-gbm-f1). The gap exists because a random split puts nearly identical beats
from the same person on both sides of the split. Phase 2 of the project (@sec-phase2) then
tries, using only cross-validation on the training patients, to close the gap for the hardest
class, supraventricular ectopic beats. #phase2-summary

#note[*What is measured on what.* Every number in this report is computed by a script in
`experiments/` on the real MIT-BIH recordings and saved under `results/`; the file is named next
to each table. Synthetic signals are used only in unit tests. No hyperparameter or threshold was
chosen by looking at the test patients (DS2); @sec-protocol explains how this is enforced.]

== Contributions

- A from-scratch Pan-Tompkins detector with the full decision logic of the paper (dual adaptive
  thresholds, T-wave rejection, search-back, irregular-rhythm rule), reaching sensitivity
  #pt-se and positive predictivity #pt-ppv on all 48 records, with an ablation of the
  irregular-rhythm rule.
- A measured comparison of the intra- versus inter-patient protocols for the same models.
- A patient-grouped cross-validation framework on DS1 used for every model-selection decision,
  feature-block ablations, per-patient feature normalisation, class weighting and threshold
  tuning, with patient-level bootstrap confidence intervals and paired comparisons.
- An honest failure analysis of why supraventricular beats do not transfer across patients.

= Background: the ECG and the heartbeat classes <sec-background>

== Where the waveform comes from

Each heartbeat starts with a spontaneous depolarisation in the _sinoatrial (SA) node_, the heart's
natural pacemaker in the right atrium. The depolarisation wave spreads across both atria, which
contract; this produces the small *P wave*. The wave then reaches the _atrioventricular (AV) node_,
which delays it by roughly a tenth of a second (the flat PR segment) so the ventricles can fill.
It then travels very quickly down the _bundle of His_ and the left and right _bundle branches_ into
the Purkinje fibres, depolarising the large ventricular muscle mass almost simultaneously. That
fast, large event is the sharp *QRS complex*, normally narrower than about 100-120 ms. Finally
the ventricles repolarise, giving the slower, rounder *T wave* (@fig-anatomy).

#figure(image("../results/figures/beat_anatomy.png", width: 78%),
  caption: [Median normal beat of record 100 after the front end of @sec-filters, aligned on the
  R peak. P, QRS and T regions marked. Source: `experiments/make_report_figures.py`.]) <fig-anatomy>

An ECG lead measures the potential difference between electrodes, i.e. the projection of the
heart's electrical dipole onto one axis. MIT-BIH records mostly use a modified limb lead II
(MLII), on which a normal QRS is a tall positive spike, and a second chest lead. Everything in
this project uses MLII.

Two quantities carry most of the diagnostic information for beat classification:

- *Timing.* The RR interval is the time between successive R peaks. A _premature_ beat arrives
  early (short RR before it) and is usually followed by a longer, _compensatory_ pause.
- *Morphology.* The shape of the QRS complex tells where the beat originated. A beat conducted
  through the normal pathway has a narrow QRS. A beat that starts in the ventricle spreads slowly
  through muscle instead of the fast conduction system, so its QRS is wide and bizarre.

== The beat classes

The MIT-BIH annotators labelled every beat with one of about 15 symbols. The ANSI/AAMI EC57
standard @aami-ec57 groups them into five classes, used by almost all later work
@dechazal2004 @luz2016:

#result-table(
  columns: (auto, 1fr, auto),
  align: (center, left, left),
  header: ([Class], [Meaning], [MIT-BIH symbols]),
  [N], [Non-ectopic: normal sinus beats, bundle-branch-block beats, escape beats], [N L R e j],
  [S], [Supraventricular ectopic: premature beats from the atria or AV junction], [A a J S],
  [V], [Ventricular ectopic: premature ventricular contractions, ventricular escape], [V E],
  [F], [Fusion of a ventricular and a normal beat], [F],
  [Q], [Paced, fusion of paced and normal, unclassifiable], [`/` `f` `Q`],
)

The classes differ in how hard they are. *V* beats are wide and look very different from normal
beats, so morphology alone separates them. *S* beats are conducted through the normal ventricular
pathway, so their QRS looks almost exactly like a normal QRS; the main evidence is that they are
_early_, plus a sometimes abnormal P wave. *F* beats are, by definition, halfway between N and V.
@fig-classes shows real examples.

#figure(image("../results/figures/class_examples.png", width: 100%),
  caption: [Thirty random DS1 beats per AAMI class (grey) and the class median (black), after the
  front end, R-normalised. S beats are morphologically nearly identical to N; V beats are wide.
  Source: `experiments/make_report_figures.py`.]) <fig-classes>

== The MIT-BIH Arrhythmia Database

The database @moody2001 @goldberger2000 contains 48 half-hour excerpts of two-channel ambulatory
ECG from 47 subjects, digitised at 360 Hz with 11-bit resolution over a 10 mV range. Every beat
was annotated independently by two cardiologists, with disagreements resolved by consensus.
Records 102, 104, 107 and 217 contain paced beats; following AAMI practice they are excluded from
classification (but are kept when scoring the detector). Records 102 and 104 also have no MLII
lead. Two practical details caused real bugs during development and are handled explicitly in
`ecgarr.data`: the lead is selected by _name_, because in record 114 the two channels are stored
in the opposite order; and annotation symbols that are not beats (rhythm changes, noise markers,
comments) are dropped before any beat-level processing.

The class distribution is extremely unbalanced (@tab-counts): about 90 % of beats are N, and the
F and Q classes are tiny. Worse, the abnormal beats are concentrated in a few patients
(@fig-sconc): in DS2, record 232 alone contributes #s232 of the #ds2-s S beats.

#counts-table

#figure(image("../results/figures/s_concentration.png", width: 72%),
  caption: [S beats per record for the twelve records with the most S beats. Blue: training set
  DS1; orange: test set DS2. Source: `experiments/make_report_figures.py`.]) <fig-sconc>

= System overview

@fig-chain shows the whole pipeline. The classification branch (top) cleans the signal,
cuts a fixed window around each R peak and classifies it. The detection branch (bottom) is the
Pan-Tompkins detector. As in de Chazal et al. @dechazal2004 and most of the literature, the
classifier is trained and evaluated on windows cut at the _reference_ R-peak annotations, so that
classification errors are not mixed up with detection errors; the detector is evaluated on its
own against the same annotations.

#figure(image("../results/figures/signal_chain.png", width: 100%),
  caption: [Signal chain. Top: classification front end and models. Bottom: Pan-Tompkins
  detector. Source: `experiments/make_report_figures.py`.]) <fig-chain>

The code is a small Python package, `ecgarr`, with one module per block: `data`, `aami`,
`filters`, `pan_tompkins`, `detection`, `beats`, `features`, `cnn`, `metrics` and `tuning`. The
scripts in `experiments/` produce every result; ten unit tests in `tests/` check the filters,
detector, scoring, metrics, feature normalisation and threshold tuning on synthetic signals.

= Front-end filter design <sec-filters>

Ambulatory ECG is contaminated by three main kinds of interference, each in a different part of
the spectrum, so the front end has one stage per kind.

#result-table(
  columns: (auto, auto, 1fr),
  align: (left, left, left),
  header: ([Interference], [Frequency], [Stage that removes it]),
  [Baseline wander (breathing, electrode motion)], [below ~0.5 Hz], [two-stage median filter + band-pass low edge],
  [Power-line interference], [60 Hz (US recordings)], [IIR notch, Q = 30],
  [Muscle noise (EMG), high-frequency noise], [broadband, above ~40 Hz], [band-pass high edge],
)

The ECG content we want to keep sits between roughly 0.5 Hz (slow ST/T components) and
40 Hz (most QRS energy is below 30 Hz).

== Baseline removal with median filters

A median filter of length $L$ replaces each sample by the median of the $L$ samples around it. It
is _not_ linear, so it has no transfer function; its useful property is that it removes any
feature narrower than about $L\/2$ while following anything wider almost exactly, and it does so
without the ringing a linear high-pass produces after a large, sharp QRS. Following de Chazal et
al. @dechazal2004 the baseline is estimated with two medians in cascade,

$ b = "med"_(600 "ms") ( "med"_(200 "ms") (x) ), quad y = x - b, $

The 200 ms median removes the QRS complex and the P wave (both narrower than 100 ms); the 600 ms
median of that removes the T wave (up to ~300 ms wide). What is left is the slow baseline, which is
subtracted. At 360 Hz the windows are 73 and 217 samples (rounded to odd lengths). @fig-frontend
shows the estimate following a strongly wandering baseline in record 105.

#figure(image("../results/figures/front_end_example.png", width: 100%),
  caption: [Record 105, 10 s. Top: raw MLII and the two-stage median baseline estimate. Bottom:
  output of the complete front end. Source: `experiments/run_detection.py`.]) <fig-frontend>

== Band-pass: Butterworth design

An $N$-th order analogue Butterworth low-pass has the maximally flat magnitude response

$ |H_a (j Omega)|^2 = 1 / (1 + (Omega \/ Omega_c)^(2N)), $

flat at $Omega = 0$ to order $2N - 1$, with no ripple in the pass band. No ripple matters here: a
filter with pass-band ripple (Chebyshev, elliptic) would add small oscillations to the waveform
that a morphology classifier could pick up. The low-pass prototype is turned into a band-pass with
edges $Omega_1, Omega_2$ by the substitution

$ s arrow.r (s^2 + Omega_0^2) / (s (Omega_2 - Omega_1)), quad Omega_0 = sqrt(Omega_1 Omega_2), $

which doubles the order, so an order-2 prototype gives a 4-pole band-pass. The analogue filter is
mapped to discrete time with the bilinear transform $s = 2 f_s (1 - z^(-1)) / (1 + z^(-1))$,
whose frequency warping $Omega = 2 f_s tan(omega \/ 2)$ is compensated by pre-warping the edges
@oppenheim2010. All of this is what `scipy.signal.butter(2, (0.5, 40), "bandpass", fs=360)` does.

The 0.5 Hz edge is only $0.5 \/ 180 approx 0.003$ of the Nyquist frequency, so the poles lie
extremely close to the unit circle. Implemented as a single high-order polynomial the filter
is numerically fragile, so it is stored and run as cascaded *second-order sections* (SOS).

== Power-line notch

A second-order IIR notch places a pair of zeros _on_ the unit circle at the line frequency
$omega_0 = 2 pi f_0 \/ f_s$ and a pair of poles just inside it at the same angle,

$ H(z) = (1 - 2 cos omega_0 z^(-1) + z^(-2)) / (1 - 2 r cos omega_0 z^(-1) + r^2 z^(-2)). $

The zeros force $H(e^(j omega_0)) = 0$; the poles, at radius $r < 1$, cancel the zeros' effect
away from $omega_0$, so the response returns to 1 within a narrow band. The closer $r$ is to 1, the
narrower the notch; to first order the -3 dB bandwidth is $Delta f approx (1 - r) f_s \/ pi$. With
$f_0 = 60$ Hz and quality factor $Q = f_0 \/ Delta f = 30$, the notch is 2 Hz wide and leaves the
ECG band untouched.

== Zero-phase (forward-backward) filtering

Every linear stage is run forwards and then backwards over the record (`sosfiltfilt`, `filtfilt`).
If the forward pass has response $H(e^(j omega))$, reversing time conjugates it, so the overall
response is

$ H_"eff" (e^(j omega)) = H(e^(j omega)) dot.op H^*(e^(j omega)) = |H(e^(j omega))|^2 , $

real and non-negative: *zero phase* and squared magnitude. Zero phase means no group delay
(R peaks stay where they are) and no phase distortion of the QRS shape, which a causal IIR filter
would introduce because its group delay varies across the band. The price is that the filter is
non-causal: it needs the future of the signal, so this front end is for offline Holter analysis,
not a real-time bedside monitor. A related subtlety: the clinical recommendation of a 0.05 Hz low
cutoff for diagnostic ECG @kligfield2007 exists mainly to avoid ST-segment distortion by the
phase response of causal high-pass filters; for beat classification with a zero-phase filter, a
0.5 Hz edge is a reasonable trade.

== Measured responses

@fig-filters plots the _effective_ (forward-backward) magnitude responses, and @tab-filters lists
the measured attenuations.

#figure(image("../results/figures/filter_responses.png", width: 100%),
  caption: [Left: effective magnitude response of the classification front end. Right: the
  Pan-Tompkins pre-processing (band-pass, derivative and their cascade). Source:
  `experiments/run_detection.py`.]) <fig-filters>

#filter-table

The table justifies the notch: the band-pass alone attenuates 60 Hz by only #bp60 dB, because a
4-pole band-pass with a 40 Hz edge rolls off slowly. The notch adds the rest, for #casc60 dB in
total, while the response at 10 Hz, in the middle of the QRS band, is #casc10 dB.

= The Pan-Tompkins QRS detector <sec-pt>

Pan and Tompkins @pan1985 published a real-time QRS detector in 1985 that is still the standard
reference. It has two parts: a linear and non-linear _pre-processing_ chain that turns the ECG into
a signal with one clean hump per beat, and a set of _decision rules_ with adaptive thresholds.
`ecgarr.pan_tompkins` implements both from the paper; @fig-pt shows every stage on record 119,
which has bigeminy (every other beat is a premature ventricular contraction).

#figure(image("../results/figures/pt_stages.png", width: 100%),
  caption: [Pan-Tompkins stages on 8 s of record 119. From top: raw ECG with reference beats
  (circles) and detections (crosses); 5-15 Hz band-pass; squared derivative; moving-window
  integral with the adaptive threshold THRESHOLD_I1. Source: `experiments/run_detection.py`.]) <fig-pt>

== Pre-processing

*Band-pass, 5-15 Hz.* Most QRS energy lies in this band, while P and T waves are mostly below
5 Hz and EMG mostly above 15 Hz. The paper used integer-coefficient filters designed for 200 Hz;
here an order-2-prototype Butterworth at 360 Hz is used instead, applied forward-backward.

*Derivative.* The five-point derivative used here is

$ y[n] = f_s / 8 (x[n+2] + 2 x[n+1] - 2 x[n-1] - x[n-2]). $

Substituting $x[n] = e^(j omega n)$ gives its frequency response:

$ H_d (e^(j omega)) = f_s / 8 (e^(2 j omega) - e^(-2 j omega) + 2 (e^(j omega) - e^(-j omega)))
  = j f_s / 4 (sin 2 omega + 2 sin omega). $

For small $omega$, $sin 2omega + 2 sin omega approx 4 omega$, so $H_d approx j f_s omega = j Omega$:
an ideal differentiator at low frequency, which rolls off towards Nyquist and therefore does not
amplify high-frequency noise. The paper's version is the same filter delayed by two samples to
make it causal; the centred form has zero delay. The derivative highlights the steep QRS slopes
and suppresses the slow P and T waves even further.

*Squaring*, $y[n]^2$, makes every value positive and emphasises large slopes over small ones.

*Moving-window integration (MWI)* averages the squared derivative over $N$ samples, a window
the width of a wide QRS (150 ms, $N = 54$ at 360 Hz). Its frequency response is the Dirichlet
kernel,

$ |H_"MWI" (e^(j omega))| = |sin(N omega \/ 2)| / (N |sin(omega \/ 2)|), $

with its first null at $f_s \/ N = 6.7$ Hz: it smooths the two or three slope peaks of each QRS
into a single hump whose height reflects both the slope and the width of the complex. The cascade
of band-pass and derivative peaks at #pt-peak Hz (@fig-filters, right).

== Decision rules

Candidate peaks of the integrated signal are compared with two adaptive levels kept for each of
the integrated (I) and band-passed (F) signals: an estimate of the signal peak height SPK and of
the noise peak height NPK. After each peak,

$ "SPK" arrow.l 0.125 dot.op "PEAK" + 0.875 dot.op "SPK" quad "(if classified as QRS)", $
$ "NPK" arrow.l 0.125 dot.op "PEAK" + 0.875 dot.op "NPK" quad "(otherwise)", $
$ "THRESHOLD1" = "NPK" + 0.25 ("SPK" - "NPK"), quad "THRESHOLD2" = 0.5 dot.op "THRESHOLD1". $

The levels are exponential moving averages with weight $1\/8$, so they track amplitude
changes over roughly the last eight peaks, and THRESHOLD1 sits a quarter of the way from the
noise level to the signal level. A candidate is a QRS if it exceeds THRESHOLD1 in _both_
signals. On top of this:

- *Refractory period.* No beat within 200 ms of the previous one (physiologically impossible).
- *T-wave discrimination.* A candidate within 360 ms of the previous beat whose maximum slope is
  less than half that of the previous QRS is labelled a T wave.
- *Search-back.* Two RR averages are tracked: RR_AVG1 over the last eight beats and RR_AVG2
  over the last eight beats whose RR was within 92-116 % of RR_AVG2 (the "regular" beats). If no
  beat is found within 166 % of RR_AVG2, the largest candidate since the last beat that exceeded
  THRESHOLD2 is taken as a missed beat, with a larger update weight of 0.25.
- *Irregular rhythm.* When the latest RR is outside 92-116 % of RR_AVG2, the thresholds are
  halved to make the detector more sensitive.

The implementation processes candidates in time order exactly like the real-time algorithm;
only the filters are non-causal. The fiducial point reported is the largest absolute value of the
band-passed signal within 75 ms of the integrated peak.

== Scoring

A detection matches a reference beat if it lies within 150 ms of it, the matching window of
AAMI EC57 @aami-ec57; matching is one-to-one. With $"TP"$ matched beats, $"FN"$ missed reference
beats and $"FP"$ unmatched detections,

$ "Se" = "TP" / ("TP" + "FN"), quad "PPV" = "TP" / ("TP" + "FP"). $

All 48 records are scored over their full length, including the paced records and including
segments of ventricular flutter in record 207 that carry no beat annotations. Many published
evaluations exclude these segments; I did not, so the numbers are slightly conservative.

== Results

#detect-table

With the paper's rules the detector finds #pt-se of the #pt-nbeats reference beats with a
positive predictivity of #pt-ppv (@tab-detect). For comparison, Pan and Tompkins reported a total
detection failure rate of 0.675 % on the same database @pan1985; the numbers are not strictly
comparable because of the different filters, sampling rate and evaluation details, but they are
of the same order. Hamilton and Tompkins later tuned these rules quantitatively on MIT-BIH
@hamilton1986.

The ablation in the second row is informative. The irregular-rhythm rule trades false positives
for sensitivity: removing it misses #pt-dfn more beats but removes #pt-dfp false detections,
and gives the higher F1. Most of that difference comes from two records (@tab-worst): record 108,
with large P waves and noise, where halving the threshold lets P and T waves through, and record
207, whose unannotated ventricular-flutter episodes produce detections that count as false
positives under any setting.

#worst-records-table

= Beat segmentation and features <sec-aami>

For each annotated beat a window from 250 ms before to 450 ms after the R peak is cut from the
front-end output (252 samples, covering P wave, QRS, ST segment and most of the T wave). Each
record is divided by its median R-peak amplitude so that differences in electrode gain between
patients do not dominate. Beats closer than the window to the record edges are dropped.

== RR features

From the sequence of reference R peaks (all beats, so that RR intervals are between true
neighbours):

- `pre`, `post`: RR interval before and after the beat;
- `local`: mean of the 10 surrounding RR intervals;
- `mean`: mean RR over the whole record;
- ratios `pre/mean`, `post/mean`, `pre/local`, `post/pre`.

The ratios are the key to transferring timing across patients. A heart rate of 90 beats per
minute is normal for one person and fast for another; "this beat came 30 % earlier than this
patient's usual rhythm" means the same for everyone.

== Morphology features

- 11 samples of the QRS region (-50 to +100 ms) and 11 samples of the T region (+150 to +450 ms),
  as in de Chazal et al. @dechazal2004;
- six summary values: R amplitude, minimum and maximum of the window, a QRS-width proxy (time
  above half the R amplitude), QRS energy, and the correlation of the beat with the record's
  median beat.

The last feature, and the per-patient centring of @sec-phase2, use all beats of the record to
build a patient template. No labels are used, but the whole recording must be available, which
is true for offline Holter analysis. In total there are 36 features.

= Models <sec-models>

== Linear discriminant analysis

LDA models each class $k$ as a Gaussian with its own mean $mu_k$ and a covariance $Sigma$ shared by
all classes. The Bayes rule then picks the class with the largest discriminant

$ delta_k (x) = x^T Sigma^(-1) mu_k - 1/2 mu_k^T Sigma^(-1) mu_k + log pi_k, $

which is linear in $x$. It has very few parameters, so it cannot memorise patient-specific
detail; de Chazal et al. @dechazal2004 used a weighted linear discriminant for exactly this
problem. The covariance is estimated with Ledoit-Wolf shrinkage @ledoit2004, which keeps it well
conditioned with correlated morphology samples. Class weighting enters through the priors
$pi_k$: setting $pi_k prop n_k^(1 - p)$ for class counts $n_k$ gives the usual priors at $p = 0$
and equal priors at $p = 1$.

== Gradient boosting

Gradient boosting @friedman2001 builds an additive model $F(x) = sum_m nu f_m (x)$ of shallow
regression trees, each fitted to the negative gradient of the loss (here multinomial
cross-entropy on softmax outputs) of the current model. `HistGradientBoostingClassifier`
@pedregosa2011 bins features into histograms for speed. It is the "strong baseline": it handles
non-linear interactions such as "short `pre` _and_ narrow QRS" naturally. Class imbalance is
handled with sample weights $w_c = (n \/ (K n_c))^p$.

== 1D convolutional network

The CNN (@tab-cnn) takes the 252-sample beat. Four blocks of convolution, batch normalisation,
ReLU and max-pooling (channels 16, 32, 64, 64; kernels 7, 5, 5, 3) are followed by global average
pooling. The receptive field of the last convolution is 54 input samples (150 ms), and 62 samples
(170 ms) after the last pooling, enough to see a whole QRS complex. The eight RR features are log-transformed and concatenated after pooling,
because timing is not visible inside a single window. A two-layer head with dropout 0.3 produces
the five logits. The network has 30,725 parameters and trains on the CPU in a few minutes.
Training uses Adam (learning rate $10^(-3)$, weight decay $10^(-4)$, cosine schedule, 12 epochs,
batch 256), class-weighted cross-entropy with $p = 0.5$, and light augmentation (random gain
±10 %, additive noise). Compact 1D CNNs of this kind were shown to work well for _patient-specific_
ECG classification by Kiranyaz et al. @kiranyaz2016.

#figure(
  result-table(
    columns: (auto, auto, auto),
    align: (left, left, right),
    header: ([Layer], [Output shape], [Parameters]),
    [Conv(1→16, k=7) + BN + ReLU + Pool], [16 × 126], [160],
    [Conv(16→32, k=5) + BN + ReLU + Pool], [32 × 63], [2,656],
    [Conv(32→64, k=5) + BN + ReLU + Pool], [64 × 31], [10,432],
    [Conv(64→64, k=3) + BN + ReLU + Pool], [64 × 15], [12,480],
    [Global average pool, concat 8 RR], [72], [0],
    [Linear(72→64) + ReLU + Dropout], [64], [4,672],
    [Linear(64→5)], [5], [325],
  ),
  caption: [1D CNN architecture (`ecgarr.cnn.BeatCNN`); parameter counts include batch-norm
  scale and shift.],
) <tab-cnn>

= Evaluation protocol <sec-protocol>

== Why a random split of beats leaks

The tempting protocol is to pool all beats of all records and split them at random into training
and test sets ("intra-patient"). The trouble is that a 30-minute recording contains about 2,000
beats from one person, recorded seconds apart, and beats of the same type from the same person
are nearly identical. With a random 80/20 split, every test beat has hundreds of near-copies from
the same patient in the training set. A classifier can then score highly by recognising the
_patient_ and the beat shape _that this patient_ produces for each class, which is useless for a
new patient. The rare classes make it worse: in DS2, 75 % of S beats come from a single record, so
a random split effectively tests whether the model remembers record 232.

The *inter-patient* protocol of de Chazal et al. @dechazal2004 fixes this. The 44 non-paced
records are split into two sets of 22, DS1 and DS2, chosen so that class proportions are roughly
similar, and *no patient is in both*:

- DS1 (training): 101, 106, 108, 109, 112, 114, 115, 116, 118, 119, 122, 124, 201, 203, 205, 207,
  208, 209, 215, 220, 223, 230;
- DS2 (test): 100, 103, 105, 111, 113, 117, 121, 123, 200, 202, 210, 212, 213, 214, 219, 221, 222,
  228, 231, 232, 233, 234.

Luz et al. @luz2016 survey the literature and show that intra-patient results are routinely
reported and are systematically far higher. Records 201 and 202 come from the same subject and
fall on opposite sides; this is a known small imperfection of the standard split, which I keep for
comparability.

== Metrics

For each class $c$ (one-vs-rest on the confusion matrix $C["true", "pred"]$),
$"Se"_c = C_(c c) \/ sum_j C_(c j)$, $"PPV"_c = C_(c c) \/ sum_i C_(i c)$ and
$F_1 = 2 "Se" dot.op "PPV" \/ ("Se" + "PPV")$. Accuracy is meaningless when 90 % of beats are N
(always predicting N scores 90 %), so the headline is the *macro-F1 over N, S, V and F*, the
unweighted mean of the four per-class F1 scores. Q is reported but left out of the average:
DS2 has only #ds2-q Q beats.

== Model selection without touching the test set

Every choice in phase 2 (feature set, class weighting, decision thresholds, hyperparameters) is
made from *out-of-fold predictions of a 5-fold cross-validation over DS1 whose folds are whole
patients* (`StratifiedGroupKFold`, stratified so that each fold gets some S, V and F beats where
possible). A validation patient is therefore never in the training folds, reproducing the DS1
$arrow.r$ DS2 condition inside the training set. Out-of-fold predictions are pooled over the five
folds before computing macro-F1. Only after a configuration was selected was it trained on all of
DS1 and evaluated once on DS2. The phase-1 hyperparameters were fixed before the first run and
never changed. Gradient boosting is always trained *without* early stopping: scikit-learn's
default early stopping holds out a random 10 % of the training beats, an intra-patient split
inside the training set (@sec-failures). Ablation rows are reported on DS2 for information, but none was chosen by its DS2
score.

== Confidence intervals

Beats within a patient are strongly correlated, so a bootstrap over beats would give intervals
that are far too narrow. Instead, the 22 DS2 patients are resampled with replacement (1,000
draws) and the metric is recomputed on the pooled confusion matrix of each draw @efron1993; the
2.5 and 97.5 percentiles form the 95 % interval. To compare two models, the _same_ resampled
patient sets are used for both and the interval of the paired difference is reported. With only
22 test patients, and S beats dominated by one of them, these intervals are wide, and that is the
honest state of the evidence.

= Phase 1 results: intra- versus inter-patient <sec-phase1>

#phase1-table

@tab-phase1 is the central result of phase 1. Both models look excellent under the leaky
intra-patient split (macro-F1 #intra-gbm-f1 and #intra-cnn-f1) and lose about #leak-gap of
macro-F1 on unseen patients. The confusion matrices (@fig-conf1) show where.

#figure(
  grid(columns: 2, gutter: 6pt,
    image("../results/figures/confusion_inter_gbm.png"), image("../results/figures/confusion_inter_cnn.png"),
    image("../results/figures/confusion_intra_gbm.png"), image("../results/figures/confusion_intra_cnn.png")),
  caption: [Confusion matrices (counts and row-normalised %). Top: inter-patient (DS2). Bottom:
  intra-patient. Left: gradient boosting; right: CNN (median of three seeds). Source:
  `experiments/run_classification.py`.]) <fig-conf1>

#figure(image("../results/figures/per_class_bars.png", width: 100%),
  caption: [Per-class sensitivity and PPV. Source: `experiments/run_classification.py`.]) <fig-bars1>

- *V transfers.* Ventricular beats are found in new patients with sensitivity #v-se-inter and PPV
  #v-ppv-inter (gradient boosting). Their morphology is distinctive in everyone.
- *S does not.* Only #s-se-inter of S beats in DS2 are recognised. Most are called N.
- *F is never recognised* in new patients. Of the 414 F training beats, 372 come from record 208;
  of the 388 F test beats, 362 come from record 213. The model learns one patient's fusion beats
  and is tested on another's.
- *The CNN is worse than gradient boosting on new patients* (#cnn-inter-f1 versus
  #inter-gbm-f1), and its V PPV collapses to #cnn-v-ppv: it calls many normal beats of unfamiliar
  patients ventricular. Learning morphology end to end from 22 patients overfits their shapes
  more than hand-crafted, RR-normalised features do.

= Phase 2: attacking S and F transfer <sec-phase2>

Phase 2 asks whether the poor S and F performance can be improved using only DS1 cross-validation
for every decision. Four levers were tried: simpler, more regularised models (LDA), feature-block
ablations (which features transfer?), per-patient normalisation of features, and class
weighting with tuned decision thresholds.

#phase2-body

= Failure analysis <sec-failures>

#failure-body

= Limitations

- *Small number of patients.* DS1 and DS2 have 22 patients each, and the rare classes come from a
  handful of them. All conclusions about S and F rest on very few people; the bootstrap intervals
  are wide for this reason, not because of too few beats.
- *Reference R peaks.* Classification uses the annotated R peaks. An end-to-end system would
  classify the beats found by the detector; with #pt-se sensitivity this would lose only a small
  number of beats, but those are not random (noisy and abnormal beats are over-represented).
- *Offline only.* The zero-phase filters, the post-RR feature and the per-patient templates all
  use the future of the signal. A real-time monitor would need causal filters and a running
  template.
- *One lead.* Only MLII is used. The second lead carries extra information, especially for
  distinguishing V from aberrated S beats.
- *Scope of tuning.* The grids in phase 2 are small, by design (CPU budget, and to limit the
  number of comparisons made on 22 patients). A wider search on DS1 might find better
  configurations; it would also be more likely to overfit the cross-validation.
- *One dataset.* No external test set (for example the INCART or other PhysioNet databases) was
  used, so generalisation beyond MIT-BIH is not measured.

= Future work

- Classify the detector's own beats end to end and report the combined Se/PPV.
- Use both leads, and explicit P-wave features (presence, PR interval), which are the
  physiological signature of supraventricular beats.
- Evaluate on an external database to test transfer beyond MIT-BIH.
- Patient-adaptive schemes, in which a cardiologist labels a few beats of each new patient, are
  known to help a lot @kiranyaz2016; the gap between the intra- and inter-patient rows of
  @tab-phase1 is an upper bound on what such adaptation could buy.
- Causal, streaming versions of the front end and features for real-time use.

= Conclusion

The DSP front end and detector work as designed: filters with measured, justified responses, and a
Pan-Tompkins detector reaching #pt-se sensitivity and #pt-ppv positive predictivity on the full
database. The classification results carry the more important lesson. The same models that reach
macro-F1 #intra-gbm-f1 when tested on beats from patients they have seen reach only
#inter-gbm-f1 on new patients, and the gap is concentrated in exactly the class (S) whose evidence
is timing and subtle P-wave changes rather than QRS shape. #conclusion-phase2

#bibliography("refs.yml", title: "References", style: "ieee")

#show: appendix

= Reproduction

All commands are run from the repository root on Windows (PowerShell) or any shell with Python
3.12. Total CPU time on an 8-thread laptop is about two hours, dominated by CNN training.

```
python -m venv --system-site-packages .venv
.venv/Scripts/pip install -r requirements.txt -e .
python scripts/download_data.py            # MIT-BIH, ~90 MB, into data/mitdb
python -m pytest -q                        # 10 unit tests
python experiments/run_detection.py        # filters + Pan-Tompkins   -> results/detection*.{json,csv}
python experiments/run_classification.py   # phase 1                  -> results/classification.json
python experiments/run_phase2.py           # CV, ablations, CIs        -> results/phase2/
python experiments/run_cnn_phase2.py       # CNN + patient channel     -> results/phase2/cnn_template.json
python experiments/make_report_figures.py  # explanatory figures
python report/make_tables.py               # tables.typ for this report
```

= Hyperparameters

#result-table(
  columns: (auto, 1fr),
  align: (left, left),
  header: ([Component], [Setting]),
  [Baseline median], [200 ms then 600 ms windows (73 and 217 samples)],
  [Band-pass], [Butterworth, order-2 prototype, 0.5-40 Hz, SOS, forward-backward],
  [Notch], [60 Hz, Q = 30, forward-backward],
  [Pan-Tompkins], [5-15 Hz Butterworth (order-2 prototype); 5-point derivative; MWI 150 ms; refractory 200 ms; T-wave window 360 ms; learning period 2 s; search-back at 166 % of RR_AVG2; fiducial search ±75 ms],
  [Beat window], [-250 ms to +450 ms (252 samples), divided by record median R amplitude],
  [GBM (phase 1)], [300 iterations, no early stopping, learning rate 0.1, 31 leaves, L2 1.0, min 20 samples per leaf, class-weight power 0.5],
  [LDA], [lsqr solver, Ledoit-Wolf shrinkage, standardised features, priors $prop n_k^(1-p)$],
  [CNN], [see @tab-cnn; Adam 1e-3, weight decay 1e-4, cosine LR, 12 epochs, batch 256, class-weight power 0.5, gain ±10 % and noise σ = 0.02 augmentation, seeds 0, 1, 2],
  [Cross-validation], [`StratifiedGroupKFold`, 5 folds over DS1 records, seed 0],
  [Threshold tuning], [coordinate ascent on S, V, F probability scales, grid 0.25-32 (22 log-spaced values), 3 rounds, on out-of-fold DS1 predictions],
  [Bootstrap], [1,000 resamples of DS2 patients, percentile 95 % intervals, seed 0],
)

#selected-hp-table

Every phase-2 configuration, with its CV and DS2 scores, is listed in @tab-stagea, @tab-stageb and
@tab-stagec and in machine-readable form in `results/phase2/ablation.csv`.
