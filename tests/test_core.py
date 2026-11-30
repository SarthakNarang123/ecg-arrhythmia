"""Unit tests for the core library. They use synthetic signals only (no download needed)."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from ecgarr.aami import AAMI_CLASSES, SYMBOL_TO_AAMI, is_beat, symbol_to_class_index
from ecgarr.beats import BeatSet, rr_features
from ecgarr.cnn import BeatCNN, class_weights, rr_inputs
from ecgarr.data import DS1, DS2, PACED
from ecgarr.detection import score_detections
from ecgarr.features import extract_features
from ecgarr.filters import apply_front_end, design_front_end, remove_baseline, zero_phase_response
from ecgarr.metrics import confusion, macro_f1, per_class
from ecgarr.pan_tompkins import detect_qrs

FS = 360


def synthetic_ecg(hr_bpm: float = 72, seconds: float = 30, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Gaussian-pulse 'ECG' (narrow QRS + broad T) with baseline wander and 60 Hz hum."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * FS)) / FS
    rr = 60 / hr_bpm
    beats = np.arange(0.5, seconds - 0.5, rr)
    beats = beats + rng.normal(0, 0.02, len(beats))
    x = np.zeros_like(t)
    for b in beats:
        x += 1.2 * np.exp(-0.5 * ((t - b) / 0.010) ** 2)          # QRS
        x += 0.3 * np.exp(-0.5 * ((t - b - 0.25) / 0.040) ** 2)   # T wave
    x += 0.5 * np.sin(2 * np.pi * 0.3 * t) + 0.1 * np.sin(2 * np.pi * 60 * t)
    x += rng.normal(0, 0.02, len(t))
    return x, np.round(beats * FS).astype(int)


def test_splits_are_disjoint_and_complete():
    assert len(DS1) == len(DS2) == 22
    assert not set(DS1) & set(DS2) and not (set(DS1) | set(DS2)) & set(PACED)


def test_aami_mapping():
    assert symbol_to_class_index("N") == 0 and symbol_to_class_index("A") == 1
    assert symbol_to_class_index("V") == 2 and symbol_to_class_index("F") == 3
    assert symbol_to_class_index("/") == 4
    assert not is_beat("+") and not is_beat("~")
    assert set(SYMBOL_TO_AAMI.values()) == set(AAMI_CLASSES)


def test_filters_reject_hum_and_wander_keep_qrs_band():
    fe = design_front_end(FS)
    f, m = zero_phase_response(fe)
    at = lambda hz: m["cascade"][np.argmin(np.abs(f - hz))]  # noqa: E731
    assert at(60) < 1e-3 and at(0.05) < 1e-2 and at(10) > 0.95
    x, _ = synthetic_ecg()
    y = apply_front_end(x, fe)
    spec = np.abs(np.fft.rfft(y)); fr = np.fft.rfftfreq(len(y), 1 / FS)
    raw = np.abs(np.fft.rfft(x))
    k60 = np.argmin(np.abs(fr - 60))
    assert spec[k60] < 0.01 * raw[k60]


def test_baseline_removal_flattens_wander():
    t = np.arange(10 * FS) / FS
    drift = np.sin(2 * np.pi * 0.2 * t)
    assert np.abs(remove_baseline(drift, FS)).max() < 0.05


def test_pan_tompkins_finds_synthetic_beats():
    x, truth = synthetic_ecg(hr_bpm=80)
    res = detect_qrs(x, FS)
    s = score_detections(truth, res.r_peaks, FS)
    assert s.sensitivity > 0.97 and s.ppv > 0.97


def test_detection_scoring_counts():
    s = score_detections(np.array([100, 500, 900]), np.array([110, 905, 2000]), FS)
    assert (s.tp, s.fn, s.fp) == (2, 1, 1)
    # A detection can match only one reference beat.
    s = score_detections(np.array([100, 120]), np.array([110]), FS)
    assert (s.tp, s.fn, s.fp) == (1, 1, 0)


def test_metrics_perfect_and_known_case():
    y = np.array([0, 0, 1, 2, 3])
    assert macro_f1(confusion(y, y)) == pytest.approx(1.0)
    c = confusion(np.array([0, 0, 1, 1]), np.array([0, 1, 1, 1]))
    pc = per_class(c)
    assert pc["N"]["se"] == pytest.approx(0.5) and pc["S"]["ppv"] == pytest.approx(2 / 3)


def test_rr_features_and_feature_matrix_shapes():
    r = np.array([0, 360, 720, 900, 1440])
    rr = rr_features(r, FS)
    assert rr.shape == (5, 4) and rr[3, 0] == pytest.approx(0.5) and rr[3, 1] == pytest.approx(1.5)
    n = 5
    beats = BeatSet(np.random.randn(n, 252).astype(np.float32), rr.astype(np.float32),
                    np.zeros(n, int), np.zeros(n, int), np.ones(n, np.float32))
    assert extract_features(beats).shape == (n, 8 + 11 + 11 + 6)


def test_cnn_forward_and_weights():
    model = BeatCNN()
    out = model(torch.randn(4, 252), torch.from_numpy(rr_inputs(np.ones((4, 4), np.float32))))
    assert out.shape == (4, 5)
    w = class_weights(np.array([0] * 90 + [1] * 10), k=5)
    assert w[1] > w[0] and w[2] == 0


def test_center_per_record_and_class_scales():
    from ecgarr.features import center_per_record
    from ecgarr.tuning import tune_class_scales
    x = np.array([[1.0], [3.0], [10.0], [14.0]])
    rec = np.array([1, 1, 2, 2])
    assert np.allclose(center_per_record(x, rec).ravel(), [-1, 1, -2, 2])
    # Class 1 is always under-scored; boosting it must raise macro-F1.
    y = np.array([0] * 50 + [1] * 10 + [2] * 10 + [3] * 10)
    p = np.zeros((80, 5)); p[:, 0] = 0.5
    p[50:60, 1] = 0.3; p[60:70, 2] = 0.9; p[70:80, 3] = 0.9
    s = tune_class_scales(p, y)
    assert s[1] > 1.6 and (p * s).argmax(1)[50:60].tolist() == [1] * 10
