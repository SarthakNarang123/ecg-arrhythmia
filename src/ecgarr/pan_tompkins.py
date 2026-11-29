"""Pan-Tompkins QRS detector, implemented from the original paper.

    J. Pan and W. J. Tompkins, "A Real-Time QRS Detection Algorithm,"
    IEEE Trans. Biomed. Eng. BME-32(3):230-236, 1985.

Signal chain (Sec. II of the paper)
-----------------------------------
``x -> band-pass 5-15 Hz -> derivative -> squaring -> moving-window integration``

* **Band-pass 5-15 Hz** keeps the QRS energy band and rejects P/T waves (mostly
  < 5 Hz), baseline wander, power line and EMG.
* **Five-point derivative** ``y[n] = (fs/8) (-x[n-2] - 2x[n-1] + 2x[n+1] + x[n+2])``
  emphasises the steep QRS slopes.
* **Squaring** makes everything positive and amplifies large slopes non-linearly.
* **Moving-window integration (MWI)** over 150 ms (about one wide QRS) turns
  the slope energy into a single hump per beat whose height is the decision
  variable.

Decision logic (Sec. III)
-------------------------
Two adaptive thresholds are kept for both the integrated signal (I) and the
band-passed signal (F)::

    SPK = 0.125 * PEAK + 0.875 * SPK      (after a peak classified as QRS)
    NPK = 0.125 * PEAK + 0.875 * NPK      (after a peak classified as noise)
    THRESHOLD1 = NPK + 0.25 * (SPK - NPK)
    THRESHOLD2 = 0.5 * THRESHOLD1          (used only in search-back)

A peak is a QRS if it exceeds THRESHOLD1 in *both* signals, subject to:

* **Refractory period** 200 ms: no two beats closer than 200 ms.
* **T-wave discrimination**: a candidate within 360 ms of the previous QRS
  whose maximal slope is less than half that of the previous QRS is a T wave.
* **Search-back**: two RR averages are tracked, RR_AVG1 (last 8 RR) and
  RR_AVG2 (last 8 RR that fell within 92-116 % of RR_AVG2). If no QRS is found
  within 166 % of RR_AVG2, the largest earlier candidate that exceeded
  THRESHOLD2 is taken as a QRS and the signal level is updated with weight 0.25.
* **Irregular rhythm**: if the latest RR falls outside 92-116 % of RR_AVG2,
  the THRESHOLD1 values are halved to increase sensitivity.

Deviations from the paper (all deliberate, all offline-only)
------------------------------------------------------------
* The paper's integer filters were designed for fs = 200 Hz. Here the band-pass
  is a 2nd-order-prototype Butterworth designed at the record's own fs and the
  derivative / MWI lengths are scaled to fs.
* Every stage is **zero-phase / centred** (forward-backward band-pass, centred
  derivative and MWI). The paper's causal version has a fixed processing delay
  that must be subtracted; the centred version has none, at the cost of being
  non-causal. The decision logic itself only ever looks at peaks in temporal
  order, exactly as in the paper.
* Candidate peaks of the MWI are pre-selected with a 200 ms minimum spacing
  (the refractory period), so the decision loop sees at most one candidate per
  refractory window.
* The fiducial point returned is the largest absolute value of the band-passed
  signal within +/-``locate_halfwidth`` of the MWI peak (the paper does not fix
  a fiducial point beyond the integrated-signal peak).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
from scipy import signal


@dataclass
class PanTompkinsResult:
    """Output of :func:`detect_qrs`.

    Attributes
    ----------
    r_peaks:   Sample indices of detected beats (fiducial points), sorted.
    bandpassed, derivative, squared, integrated:
               Intermediate signals of the processing chain (same length as input).
    threshold_i1:
               (sample, THRESHOLD_I1) at each candidate peak, for plotting how
               the adaptive threshold evolves.
    searchback: Sample indices of beats recovered by search-back.
    """

    r_peaks: np.ndarray
    bandpassed: np.ndarray
    derivative: np.ndarray
    squared: np.ndarray
    integrated: np.ndarray
    threshold_i1: np.ndarray
    searchback: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))


def preprocess(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run the Pan-Tompkins signal chain.

    Returns ``(bandpassed, derivative, squared, integrated)``.
    """
    sos = bandpass_design(fs)
    bp = signal.sosfiltfilt(sos, np.asarray(x, dtype=np.float64))
    # Centred five-point derivative. np.convolve flips the kernel, so the
    # kernel [1, 2, 0, -2, -1] produces  x[n+2] + 2x[n+1] - 2x[n-1] - x[n-2].
    deriv = np.convolve(bp, np.array([1.0, 2.0, 0.0, -2.0, -1.0]) * (fs / 8.0), mode="same")
    sq = deriv**2
    n_win = max(1, int(round(0.150 * fs)))
    mwi = np.convolve(sq, np.ones(n_win) / n_win, mode="same")
    return bp, deriv, sq, mwi


def bandpass_design(fs: float, band: tuple[float, float] = (5.0, 15.0)) -> np.ndarray:
    """SOS of the 5-15 Hz Butterworth QRS band-pass (2nd-order prototype)."""
    return signal.butter(2, band, btype="bandpass", fs=fs, output="sos")


def detect_qrs(
    x: np.ndarray,
    fs: float,
    *,
    refractory: float = 0.200,
    t_wave_window: float = 0.360,
    learning_period: float = 2.0,
    locate_halfwidth: float = 0.075,
    irregular_halving: bool = True,
) -> PanTompkinsResult:
    """Detect QRS complexes in a single-lead ECG.

    Parameters
    ----------
    x:                Raw (or baseline-corrected) ECG, any units.
    fs:               Sampling frequency (Hz).
    refractory:       Minimum spacing between beats (s).
    t_wave_window:    Candidates closer than this to the last QRS get the
                      T-wave slope test (s).
    learning_period:  Initial segment used to initialise the signal and noise
                      levels (s); the paper uses 2 s.
    locate_halfwidth: Half-width (s) of the window around the MWI peak searched
                      for the fiducial point in the band-passed signal.
    irregular_halving: Halve THRESHOLD1 when the rhythm is irregular (paper
                      behaviour). Exposed so its effect can be measured.
    """
    bp, deriv, sq, mwi = preprocess(x, fs)
    abs_bp = np.abs(bp)
    abs_slope = np.abs(deriv)
    n = len(x)
    half = max(1, int(round(locate_halfwidth * fs)))
    refr = int(round(refractory * fs))
    t_win = int(round(t_wave_window * fs))

    # ---- Learning phase: initial signal / noise levels -----------------------
    n_learn = min(n, int(learning_period * fs))
    spki, npki = 0.25 * mwi[:n_learn].max(), 0.5 * mwi[:n_learn].mean()
    spkf, npkf = 0.25 * abs_bp[:n_learn].max(), 0.5 * abs_bp[:n_learn].mean()

    # ---- RR bookkeeping ---------------------------------------------------
    rr_recent: deque[int] = deque(maxlen=8)    # feeds RR_AVG1
    rr_selected: deque[int] = deque(maxlen=8)  # feeds RR_AVG2 (regular beats only)
    rr_avg2 = float(fs)  # until beats are seen, assume 60 bpm
    n_rejected = 0       # consecutive RRs outside the 92-116 % band
    irregular = False

    candidates, _ = signal.find_peaks(mwi, distance=max(1, refr))

    qrs: list[int] = []          # MWI peak positions of accepted beats
    qrs_slope: list[float] = []  # max slope of each accepted beat (T-wave test)
    searchback_hits: list[int] = []
    pending_noise: list[tuple[int, float, float]] = []  # (pos, peak_i, peak_f) since last QRS
    thr_trace: list[tuple[int, float]] = []

    def local(arr: np.ndarray, p: int) -> float:
        return float(arr[max(0, p - half): min(n, p + half + 1)].max())

    def accept(p: int, peak_i: float, peak_f: float, weight: float) -> None:
        """Register a QRS at MWI position p and update levels + RR averages."""
        nonlocal spki, spkf, rr_avg2, n_rejected, irregular
        spki = weight * peak_i + (1 - weight) * spki
        spkf = weight * peak_f + (1 - weight) * spkf
        if qrs:
            rr = p - qrs[-1]
            rr_recent.append(rr)
            if 0.92 * rr_avg2 <= rr <= 1.16 * rr_avg2:
                rr_selected.append(rr)
                n_rejected = 0
                irregular = False
            else:
                n_rejected += 1
                irregular = True
                # Paper: if the rhythm has genuinely changed (8 RRs in a row
                # outside the band), RR_AVG2 is reset to RR_AVG1.
                if n_rejected >= 8:
                    rr_selected.clear()
                    rr_selected.extend(rr_recent)
                    n_rejected = 0
            rr_avg2 = float(np.mean(rr_selected)) if rr_selected else float(np.mean(rr_recent))
        qrs.append(p)
        qrs_slope.append(local(abs_slope, p))
        pending_noise.clear()

    def thresholds() -> tuple[float, float]:
        ti1 = npki + 0.25 * (spki - npki)
        tf1 = npkf + 0.25 * (spkf - npkf)
        if irregular_halving and irregular:
            ti1, tf1 = 0.5 * ti1, 0.5 * tf1
        return ti1, tf1

    for p in candidates:
        p = int(p)
        # ---- Search-back: a beat was probably missed --------------------------
        while qrs and pending_noise and (p - qrs[-1]) > 1.66 * rr_avg2:
            ti1, tf1 = thresholds()
            ok = [c for c in pending_noise
                  if c[1] > 0.5 * ti1 and c[2] > 0.5 * tf1 and c[0] - qrs[-1] > refr]
            if not ok:
                break
            pos, pk_i, pk_f = max(ok, key=lambda c: c[1])
            later = [c for c in pending_noise if c[0] > pos]
            accept(pos, pk_i, pk_f, weight=0.25)
            searchback_hits.append(pos)
            pending_noise.extend(later)  # candidates after the recovered beat stay eligible

        if qrs and p - qrs[-1] <= refr:
            continue  # inside refractory period of a (search-back) beat

        peak_i = float(mwi[p])
        peak_f = local(abs_bp, p)
        ti1, tf1 = thresholds()
        thr_trace.append((p, ti1))

        is_qrs = peak_i > ti1 and peak_f > tf1
        if is_qrs and qrs and p - qrs[-1] < t_win:
            # T-wave discrimination: a T wave has a much smaller slope.
            if local(abs_slope, p) < 0.5 * qrs_slope[-1]:
                is_qrs = False

        if is_qrs:
            accept(p, peak_i, peak_f, weight=0.125)
        else:
            npki = 0.125 * peak_i + 0.875 * npki
            npkf = 0.125 * peak_f + 0.875 * npkf
            pending_noise.append((p, peak_i, peak_f))

    # ---- Fiducial point: largest |band-passed| near each MWI peak -------------
    r = np.array(
        [max(0, p - half) + int(np.argmax(abs_bp[max(0, p - half): min(n, p + half + 1)]))
         for p in qrs],
        dtype=np.int64,
    )
    r = np.unique(r)
    sb = np.array(sorted(searchback_hits), dtype=np.int64)
    return PanTompkinsResult(
        r_peaks=r,
        bandpassed=bp,
        derivative=deriv,
        squared=sq,
        integrated=mwi,
        threshold_i1=np.array(thr_trace, dtype=np.float64).reshape(-1, 2),
        searchback=sb,
    )
