"""Front-end filtering for the ECG classifier.

Three artefacts dominate ambulatory ECG and each gets its own stage:

1. **Baseline wander** (< ~0.5 Hz: respiration, electrode motion). Removed with
   the two-stage median filter of de Chazal et al. (2004): a 200 ms median
   removes the QRS complex and P wave, a 600 ms median of that removes the T
   wave, and what is left is the baseline estimate, which is subtracted. A
   median filter is non-linear, so it has no frequency response in the usual
   sense; its advantage over a linear high-pass is that it does not ring or
   smear the large, sharp QRS into the ST segment.

2. **Power-line interference** at 60 Hz (MIT-BIH was recorded in Boston). A
   second-order IIR notch (``scipy.signal.iirnotch``) with quality factor
   Q = 30 has a -3 dB bandwidth of f0/Q = 2 Hz, so it removes the line
   component while touching almost nothing in the 0.5-40 Hz ECG band.

3. **Broadband noise** (muscle / EMG, residual drift). A Butterworth band-pass,
   0.5-40 Hz. 40 Hz keeps the QRS (most of its energy is below ~30 Hz) and
   0.5 Hz removes residual drift left by the median stage.

All linear filters are applied **forward-backward** (``sosfiltfilt`` /
``filtfilt``). This makes the overall response zero-phase - no group delay and
no phase distortion of the QRS shape, which matters both for the R-peak
location and for morphology features - and squares the magnitude response
(the effective order doubles). The price is that the filter is non-causal, so
this front end is for offline (Holter-style) analysis, not a real-time monitor.

Butterworth is chosen for its maximally flat pass band (no ripple added to the
waveform) and filters are kept in second-order sections (SOS) for numerical
stability, which matters for the 0.5 Hz edge at fs = 360 Hz (the pole radius
is very close to 1).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage, signal


def _odd(n: float) -> int:
    """Round to the nearest odd integer >= 1 (median filters need odd lengths)."""
    k = int(round(n))
    return k + 1 if k % 2 == 0 else max(k, 1)


def baseline_median(x: np.ndarray, fs: float, w1: float = 0.2, w2: float = 0.6) -> np.ndarray:
    """Estimate baseline wander with a cascade of two median filters.

    Parameters
    ----------
    x:      ECG signal.
    fs:     Sampling frequency (Hz).
    w1, w2: Window lengths in seconds of the first (QRS/P-removing) and second
            (T-removing) median filters. Defaults follow de Chazal et al. (2004).

    Returns
    -------
    The baseline estimate, same shape as ``x``.
    """
    stage1 = ndimage.median_filter(x, size=_odd(w1 * fs), mode="nearest")
    return ndimage.median_filter(stage1, size=_odd(w2 * fs), mode="nearest")


def remove_baseline(x: np.ndarray, fs: float) -> np.ndarray:
    """Return ``x`` minus its two-stage median baseline estimate."""
    return x - baseline_median(x, fs)


@dataclass(frozen=True)
class FrontEnd:
    """Designed filter coefficients for the classification front end.

    Attributes
    ----------
    fs:          Sampling frequency the filters were designed for.
    bandpass_sos: Butterworth band-pass in second-order sections.
    notch_ba:    (b, a) coefficients of the power-line notch.
    """

    fs: float
    bandpass_sos: np.ndarray
    notch_ba: tuple[np.ndarray, np.ndarray]


def design_front_end(
    fs: float,
    band: tuple[float, float] = (0.5, 40.0),
    order: int = 2,
    line_freq: float = 60.0,
    notch_q: float = 30.0,
) -> FrontEnd:
    """Design the band-pass and notch filters.

    Parameters
    ----------
    fs:        Sampling frequency (Hz).
    band:      (low, high) -3 dB edges of the band-pass in Hz (single pass).
    order:     Butterworth prototype order. A band-pass designed from an
               order-``order`` prototype has ``2*order`` poles; after
               forward-backward filtering the magnitude roll-off is that of
               order ``2*order`` per edge.
    line_freq: Power-line frequency to notch out (60 Hz in North America).
    notch_q:   Notch quality factor; -3 dB bandwidth = line_freq / notch_q.
    """
    nyq = fs / 2.0
    if not 0 < band[0] < band[1] < nyq:
        raise ValueError(f"band {band} must satisfy 0 < low < high < fs/2 = {nyq}")
    sos = signal.butter(order, band, btype="bandpass", fs=fs, output="sos")
    b, a = signal.iirnotch(line_freq, notch_q, fs=fs)
    return FrontEnd(fs=fs, bandpass_sos=sos, notch_ba=(b, a))


def apply_front_end(x: np.ndarray, fe: FrontEnd, baseline: bool = True) -> np.ndarray:
    """Run the full front end: median baseline removal -> notch -> band-pass.

    All linear stages are zero-phase (forward-backward).
    """
    y = remove_baseline(x, fe.fs) if baseline else np.asarray(x, dtype=np.float64)
    b, a = fe.notch_ba
    y = signal.filtfilt(b, a, y)
    return signal.sosfiltfilt(fe.bandpass_sos, y)


def zero_phase_response(
    fe: FrontEnd, n_freqs: int = 4096
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Magnitude responses (linear) of each linear stage *as applied* (forward-backward).

    Forward-backward filtering multiplies the response by its conjugate, so the
    effective magnitude is ``|H(f)|**2`` and the phase is zero.

    Returns
    -------
    freqs:  Frequency grid in Hz, shape ``(n_freqs,)``.
    mags:   ``{"bandpass", "notch", "cascade"}`` -> effective magnitude.
    """
    f, h_bp = signal.sosfreqz(fe.bandpass_sos, worN=n_freqs, fs=fe.fs)
    _, h_n = signal.freqz(*fe.notch_ba, worN=n_freqs, fs=fe.fs)
    bp = np.abs(h_bp) ** 2
    nt = np.abs(h_n) ** 2
    return f, {"bandpass": bp, "notch": nt, "cascade": bp * nt}
