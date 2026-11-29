"""Scoring a beat detector against reference annotations.

A detection is a true positive (TP) if it lies within ``tolerance`` seconds of
a reference beat that has not already been matched; unmatched reference beats
are false negatives (FN) and unmatched detections false positives (FP). The
150 ms matching window is the one specified by ANSI/AAMI EC57 for beat-by-beat
comparison.

    Sensitivity  Se  = TP / (TP + FN)   (fraction of true beats found)
    Positive predictivity PPV = TP / (TP + FP)   (fraction of detections that are real)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class DetectionScore:
    """Beat-detection counts and derived metrics for one or more records."""

    tp: int
    fn: int
    fp: int

    @property
    def sensitivity(self) -> float:
        """TP / (TP + FN); NaN when there are no reference beats."""
        d = self.tp + self.fn
        return self.tp / d if d else float("nan")

    @property
    def ppv(self) -> float:
        """TP / (TP + FP); NaN when there are no detections."""
        d = self.tp + self.fp
        return self.tp / d if d else float("nan")

    @property
    def f1(self) -> float:
        """Harmonic mean of sensitivity and PPV."""
        return 2 * self.tp / (2 * self.tp + self.fn + self.fp) if self.tp else 0.0

    def __add__(self, other: "DetectionScore") -> "DetectionScore":
        return DetectionScore(self.tp + other.tp, self.fn + other.fn, self.fp + other.fp)


def match_beats(
    reference: np.ndarray, detected: np.ndarray, tolerance_samples: int
) -> tuple[np.ndarray, np.ndarray]:
    """One-to-one matching of detections to reference beats.

    Each reference beat is matched to the nearest still-unmatched detection
    within ``tolerance_samples``. Because consecutive beats are >= 200 ms apart
    and the tolerance is 150 ms, a greedy nearest-neighbour sweep over the
    sorted lists gives the same result as an optimal assignment in practice.

    Returns
    -------
    ref_matched: boolean mask over ``reference``.
    det_matched: boolean mask over ``detected``.
    """
    ref = np.sort(np.asarray(reference, dtype=np.int64))
    det = np.sort(np.asarray(detected, dtype=np.int64))
    ref_m = np.zeros(len(ref), dtype=bool)
    det_m = np.zeros(len(det), dtype=bool)
    if len(ref) == 0 or len(det) == 0:
        return ref_m, det_m
    # Index of the first detection >= each reference beat.
    idx = np.searchsorted(det, ref)
    for i, r in enumerate(ref):
        best, best_d = -1, tolerance_samples + 1
        for j in (idx[i] - 1, idx[i]):  # nearest neighbours on either side
            if 0 <= j < len(det) and not det_m[j]:
                d = abs(int(det[j]) - int(r))
                if d < best_d:
                    best, best_d = j, d
        if best >= 0 and best_d <= tolerance_samples:
            ref_m[i] = True
            det_m[best] = True
    return ref_m, det_m


def score_detections(
    reference: np.ndarray, detected: np.ndarray, fs: float, tolerance: float = 0.150
) -> DetectionScore:
    """Count TP / FN / FP of ``detected`` against ``reference`` beat positions."""
    tol = int(round(tolerance * fs))
    ref_m, det_m = match_beats(reference, detected, tol)
    return DetectionScore(tp=int(ref_m.sum()), fn=int((~ref_m).sum()), fp=int((~det_m).sum()))
