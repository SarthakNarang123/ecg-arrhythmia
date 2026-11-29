"""Beat segmentation: fixed windows around R peaks plus RR intervals.

Beats are cut at the *reference* R-peak annotations, the standard protocol in
the classification literature (de Chazal et al. 2004), so that classification
results are not confounded with detection errors. The detector is evaluated
separately (see :mod:`ecgarr.detection`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .aami import BEAT_SYMBOLS, symbol_to_class_index
from .data import Record
from .filters import FrontEnd, apply_front_end, design_front_end

#: Window around each R peak, in seconds: 250 ms before (P wave, PR segment)
#: and 450 ms after (QRS, ST segment and most of the T wave).
PRE_S, POST_S = 0.25, 0.45


@dataclass
class BeatSet:
    """All classifiable beats of one or more records.

    Attributes
    ----------
    waves:   Filtered beat waveforms, shape ``(n_beats, window)``, scaled per record.
    rr:      RR features, shape ``(n_beats, 4)``: pre-RR, post-RR, local mean RR
             (10 beats centred), record mean RR, all in seconds.
    labels:  AAMI class index (0=N, 1=S, 2=V, 3=F, 4=Q).
    records: Record number of each beat (for grouping / bootstrap).
    template_corr: Correlation of each beat with its record's median beat.
    """

    waves: np.ndarray
    rr: np.ndarray
    labels: np.ndarray
    records: np.ndarray
    template_corr: np.ndarray

    @staticmethod
    def concat(sets: list["BeatSet"]) -> "BeatSet":
        return BeatSet(*(np.concatenate([getattr(s, f) for s in sets])
                         for f in ("waves", "rr", "labels", "records", "template_corr")))

    def subset(self, idx: np.ndarray) -> "BeatSet":
        return BeatSet(self.waves[idx], self.rr[idx], self.labels[idx],
                       self.records[idx], self.template_corr[idx])


def rr_features(r_peaks: np.ndarray, fs: float, local_n: int = 10) -> np.ndarray:
    """RR features for every beat in a sorted R-peak sequence.

    The first and last beats copy their neighbour's RR so every beat gets a value.
    """
    rr = np.diff(r_peaks) / fs
    pre = np.concatenate([[rr[0]], rr])
    post = np.concatenate([rr, [rr[-1]]])
    kernel = np.ones(local_n) / local_n
    local = np.convolve(np.pad(pre, local_n // 2, mode="edge"), kernel, mode="same")
    local = local[local_n // 2: local_n // 2 + len(pre)]
    mean = np.full_like(pre, rr.mean())
    return np.stack([pre, post, local, mean], axis=1)


def segment_record(rec: Record, fe: FrontEnd | None = None) -> BeatSet:
    """Filter a record and cut one window per annotated beat."""
    fe = fe or design_front_end(rec.fs)
    y = apply_front_end(rec.signal, fe)
    is_beat = np.isin(rec.ann_symbols, list(BEAT_SYMBOLS))
    r = rec.ann_samples[is_beat]
    sym = rec.ann_symbols[is_beat]
    rr = rr_features(r, rec.fs)  # computed on *all* beats so RRs are true neighbours
    pre, post = int(PRE_S * rec.fs), int(POST_S * rec.fs)
    keep = (r - pre >= 0) & (r + post <= len(y))
    r, sym, rr = r[keep], sym[keep], rr[keep]
    idx = r[:, None] + np.arange(-pre, post)[None, :]
    waves = y[idx]
    # Per-record amplitude normalisation: divide by the median R amplitude so
    # gain differences between patients/electrodes do not dominate.
    scale = np.median(np.abs(waves[:, pre])) + 1e-8
    waves = (waves / scale).astype(np.float32)
    template = np.median(waves, axis=0)
    wc = waves - waves.mean(1, keepdims=True)
    tc = template - template.mean()
    corr = (wc @ tc) / (np.linalg.norm(wc, axis=1) * np.linalg.norm(tc) + 1e-8)
    labels = np.array([symbol_to_class_index(s) for s in sym], dtype=np.int64)
    return BeatSet(waves, rr.astype(np.float32), labels,
                   np.full(len(r), rec.name), corr.astype(np.float32))
