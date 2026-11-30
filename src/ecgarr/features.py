"""Hand-crafted features for the gradient-boosting baseline.

Feature groups (in the spirit of de Chazal et al. 2004):

* **RR (8):** pre-RR, post-RR, local mean RR, record mean RR, and the ratios
  pre/mean, post/mean, pre/local, post/pre. The ratios normalise each
  patient's heart rate, which is what lets RR timing transfer across patients:
  a premature (S or V) beat has a short pre-RR *relative to that patient's
  rhythm* and usually a compensatory long post-RR.
* **Morphology samples:** the beat downsampled on two windows: QRS
  (-50 to +100 ms, every ~14 ms) and T wave (+150 to +450 ms, every ~28 ms).
* **Morphology summary (6):** R amplitude, min and max of the window, QRS
  width proxy (samples above half the R amplitude within the QRS window),
  QRS energy, and the correlation with the record's median beat (an
  unsupervised, label-free patient template).
"""

from __future__ import annotations

import numpy as np

from .beats import PRE_S, BeatSet


def extract_features(beats: BeatSet, fs: float = 360.0) -> np.ndarray:
    """Return the feature matrix, shape ``(n_beats, n_features)``."""
    rr = beats.rr.astype(np.float64)
    pre, post, local, mean = rr.T
    rr_f = np.stack([pre, post, local, mean, pre / mean, post / mean, pre / local, post / pre], 1)

    w = beats.waves.astype(np.float64)
    r = int(PRE_S * fs)  # R-peak index inside the window
    qrs_idx = r + np.round(np.linspace(-0.05, 0.10, 11) * fs).astype(int)
    t_idx = r + np.round(np.linspace(0.15, 0.45, 11) * fs).astype(int)
    t_idx = np.clip(t_idx, 0, w.shape[1] - 1)
    qrs = w[:, r - int(0.05 * fs): r + int(0.10 * fs)]
    r_amp = w[:, r]
    width = (np.abs(qrs) > 0.5 * np.abs(r_amp)[:, None]).sum(1) / fs
    summary = np.stack([r_amp, w.min(1), w.max(1), width, (qrs**2).sum(1) / fs,
                        beats.template_corr.astype(np.float64)], 1)
    return np.concatenate([rr_f, w[:, qrs_idx], w[:, t_idx], summary], 1).astype(np.float32)


# ---------------------------------------------------------------------------
# Phase 2: named feature blocks and per-patient normalisation for ablations.
# ---------------------------------------------------------------------------

#: Column indices of each block inside :func:`extract_features`' output.
BLOCKS: dict[str, list[int]] = {
    "rr_abs": [0, 1, 2, 3],          # pre, post, local mean, record mean (seconds)
    "rr_record": [4, 5, 7],          # pre/mean, post/mean, post/pre
    "rr_local": [6],                 # pre/local (local = 10-beat centred mean)
    "qrs": list(range(8, 19)),       # QRS samples
    "twave": list(range(19, 30)),    # T-wave samples
    "summary": list(range(30, 36)),  # R amp, min, max, width, energy, template corr
}


def select_blocks(x: np.ndarray, names: tuple[str, ...]) -> np.ndarray:
    """Columns of the feature matrix ``x`` belonging to the named blocks."""
    return x[:, [i for n in names for i in BLOCKS[n]]]


def center_per_record(x: np.ndarray, records: np.ndarray) -> np.ndarray:
    """Subtract each record's (patient's) median from every feature column.

    This is unsupervised, label-free patient normalisation: a feature then
    measures how far a beat is from *that patient's* typical beat, rather than
    from the training population. It uses all beats of the record, i.e. it
    assumes the whole recording is available (offline Holter analysis).
    """
    out = np.empty_like(x)
    for r in np.unique(records):
        m = records == r
        out[m] = x[m] - np.median(x[m], axis=0)
    return out
