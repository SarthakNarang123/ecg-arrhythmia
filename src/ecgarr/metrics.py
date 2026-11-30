"""Classification metrics in AAMI EC57 style.

For each class c (one-vs-rest from the confusion matrix ``C[true, pred]``):

    Se_c  = C[c, c] / sum_j C[c, j]   (sensitivity / recall)
    PPV_c = C[c, c] / sum_i C[i, c]   (positive predictivity / precision)
    F1_c  = 2 Se PPV / (Se + PPV)

Accuracy is dominated by class N (~90 % of beats), so the headline metric is
the **macro-F1 over N, S, V, F**. Q is excluded from the macro average because
the inter-patient test set has only a handful of Q beats (its F1 is noise).
"""

from __future__ import annotations

import numpy as np

from .aami import AAMI_CLASSES


def confusion(y_true: np.ndarray, y_pred: np.ndarray, k: int = len(AAMI_CLASSES)) -> np.ndarray:
    """Confusion matrix ``C[true, pred]`` with ``k`` classes."""
    c = np.zeros((k, k), dtype=np.int64)
    np.add.at(c, (np.asarray(y_true), np.asarray(y_pred)), 1)
    return c


def per_class(c: np.ndarray) -> dict[str, dict[str, float]]:
    """Per-class Se, PPV, F1 and support from a confusion matrix (NaN if undefined)."""
    out = {}
    for i, name in enumerate(AAMI_CLASSES):
        tp, support, predicted = c[i, i], c[i].sum(), c[:, i].sum()
        se = tp / support if support else float("nan")
        ppv = tp / predicted if predicted else float("nan")
        f1 = 2 * tp / (support + predicted) if (support + predicted) else float("nan")
        out[name] = {"se": float(se), "ppv": float(ppv), "f1": float(f1), "support": int(support)}
    return out


def macro_f1(c: np.ndarray, classes: tuple[str, ...] = ("N", "S", "V", "F")) -> float:
    """Unweighted mean F1 over ``classes``."""
    pc = per_class(c)
    return float(np.mean([pc[k]["f1"] for k in classes]))


def summarize(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """All metrics as a JSON-serialisable dict."""
    c = confusion(y_true, y_pred)
    return {"accuracy": float(np.trace(c) / c.sum()), "macro_f1_NSVF": macro_f1(c),
            "per_class": per_class(c), "confusion": c.tolist()}


def record_bootstrap_ci(
    y_true: np.ndarray, y_pred: np.ndarray, records: np.ndarray,
    n_boot: int = 1000, seed: int = 0, alpha: float = 0.05,
) -> tuple[float, float]:
    """Percentile CI of macro-F1 resampling *records* (patients) with replacement.

    Beats from one patient are strongly correlated, so resampling beats would
    give a far too narrow interval; the patient is the unit of generalisation.
    """
    rng = np.random.default_rng(seed)
    uniq = np.unique(records)
    per_rec = {r: confusion(y_true[records == r], y_pred[records == r]) for r in uniq}
    stats = []
    for _ in range(n_boot):
        c = sum(per_rec[r] for r in rng.choice(uniq, len(uniq), replace=True))
        stats.append(macro_f1(c))
    lo, hi = np.nanpercentile(stats, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def bootstrap_records(
    y_true: np.ndarray, preds: dict[str, np.ndarray], records: np.ndarray, stat,
    n_boot: int = 1000, seed: int = 0, alpha: float = 0.05,
) -> dict[str, tuple[float, float, float]]:
    """Patient-level bootstrap of ``stat(confusion) -> float`` for several prediction sets.

    The same resampled patient sets are used for every entry of ``preds``, so
    differences between models can be read from paired draws (key ``"A - B"``
    is added for the first two entries).

    Returns ``{name: (point, lo, hi)}``.
    """
    rng = np.random.default_rng(seed)
    uniq = np.unique(records)
    cms = {k: {r: confusion(y_true[records == r], p[records == r]) for r in uniq} for k, p in preds.items()}
    draws: dict[str, list[float]] = {k: [] for k in preds}
    for _ in range(n_boot):
        pick = rng.choice(uniq, len(uniq), replace=True)
        for k in preds:
            draws[k].append(stat(sum(cms[k][r] for r in pick)))
    out = {}
    keys = list(preds)
    for k in keys:
        lo, hi = np.nanpercentile(draws[k], [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[k] = (stat(sum(cms[k].values())), float(lo), float(hi))
    if len(keys) >= 2:
        d = np.array(draws[keys[0]]) - np.array(draws[keys[1]])
        lo, hi = np.nanpercentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[f"{keys[0]} - {keys[1]}"] = (out[keys[0]][0] - out[keys[1]][0], float(lo), float(hi))
    return out


def sensitivity_of(cls: int):
    """Return ``stat(confusion)`` giving the sensitivity of class index ``cls``."""
    return lambda c: float(c[cls, cls] / c[cls].sum()) if c[cls].sum() else float("nan")
