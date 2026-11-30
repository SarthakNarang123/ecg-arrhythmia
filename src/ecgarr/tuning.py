"""Patient-grouped cross-validation on DS1 and post-hoc decision thresholds.

Model selection must never look at DS2. Every choice in phase 2 (feature set,
class weighting, hyperparameters, decision thresholds) is made from
*out-of-fold* predictions of a cross-validation over DS1 in which folds are
whole patients (records), so a validation patient is never seen in training -
the same condition as the DS1 -> DS2 test.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from .metrics import confusion, macro_f1


def grouped_folds(labels: np.ndarray, records: np.ndarray, n_splits: int = 5, seed: int = 0):
    """Folds of whole records, stratified so each fold gets some S / V / F beats where possible."""
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return list(cv.split(np.zeros(len(labels)), labels, groups=records))


def oof_proba(
    fit_predict: Callable[[np.ndarray, np.ndarray], np.ndarray],
    labels: np.ndarray, folds, n_classes: int = 5,
) -> np.ndarray:
    """Out-of-fold class probabilities.

    ``fit_predict(train_idx, test_idx)`` must return an ``(len(test_idx), n_classes)``
    probability matrix.
    """
    p = np.zeros((len(labels), n_classes))
    for tr, te in folds:
        p[te] = fit_predict(tr, te)
    return p


def tune_class_scales(
    proba: np.ndarray, labels: np.ndarray,
    grid: np.ndarray = np.geomspace(0.25, 32, 22), rounds: int = 3,
) -> np.ndarray:
    """Per-class multipliers ``s`` on probabilities maximising macro-F1 of ``argmax(s * p)``.

    Coordinate ascent over the S, V and F scales (N fixed at 1, Q left at 1).
    Equivalent to moving the decision thresholds of a Bayes classifier, i.e.
    changing the assumed class priors. Must be fitted on out-of-fold
    predictions, never on the test set.
    """
    s = np.ones(proba.shape[1])
    best = macro_f1(confusion(labels, (proba * s).argmax(1)))
    for _ in range(rounds):
        for c in (1, 2, 3):
            for g in grid:
                t = s.copy(); t[c] = g
                f = macro_f1(confusion(labels, (proba * t).argmax(1)))
                if f > best + 1e-9:
                    best, s = f, t
    return s
