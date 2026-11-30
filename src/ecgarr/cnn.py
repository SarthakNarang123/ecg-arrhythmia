"""A small 1D CNN for beat classification (CPU-sized, 30,725 parameters).

Architecture::

    beat (1 x 252)                                    RR features (8, log-scaled ratios)
      -> 4 x [Conv1d -> BatchNorm -> ReLU -> MaxPool(2)]        |
         channels 16, 32, 64, 64; kernels 7, 5, 5, 3            |
      -> global average pool (64)  ------------- concat --------+
      -> Linear(72, 64) -> ReLU -> Dropout(0.3) -> Linear(64, 5)

The convolutional trunk learns morphology; the RR vector is concatenated after
pooling because timing (prematurity) is the main cue for S beats and is not
visible inside a single 700 ms window. Giving both models the same RR
information keeps the CNN-vs-boosting comparison about *morphology
representation*, not about who got the timing features.

Class imbalance is handled with a class-weighted cross-entropy, weights
``w_c = (n / (K n_c)) ** 0.5`` (square-root inverse frequency). Full inverse
frequency would weight the ~8 Q training beats by ~1000x and destabilise
training; the square root is a common compromise.
"""

from __future__ import annotations

import numpy as np
import torch
from torch import nn

from .beats import BeatSet


def rr_inputs(rr: np.ndarray) -> np.ndarray:
    """The 8 RR inputs (same definitions as the boosting features), log-scaled."""
    pre, post, local, mean = rr.T.astype(np.float64)
    f = np.stack([pre, post, local, mean, pre / mean, post / mean, pre / local, post / pre], 1)
    return np.log(np.clip(f, 1e-3, None)).astype(np.float32)


class BeatCNN(nn.Module):
    """1D CNN over the beat waveform with RR features fused before the classifier."""

    def __init__(self, n_classes: int = 5, n_rr: int = 8, use_rr: bool = True, in_channels: int = 1) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        c_in = in_channels
        for c_out, k in ((16, 7), (32, 5), (64, 5), (64, 3)):
            layers += [nn.Conv1d(c_in, c_out, k, padding=k // 2), nn.BatchNorm1d(c_out),
                       nn.ReLU(), nn.MaxPool1d(2)]
            c_in = c_out
        self.trunk = nn.Sequential(*layers)
        self.use_rr = use_rr
        self.head = nn.Sequential(nn.Linear(c_in + (n_rr if use_rr else 0), 64), nn.ReLU(),
                                  nn.Dropout(0.3), nn.Linear(64, n_classes))

    def forward(self, wave: torch.Tensor, rr: torch.Tensor) -> torch.Tensor:
        """``wave``: (B, L) or (B, C, L), ``rr``: (B, n_rr) -> logits (B, n_classes)."""
        h = self.trunk(wave if wave.dim() == 3 else wave.unsqueeze(1)).mean(-1)
        if self.use_rr:
            h = torch.cat([h, rr], 1)
        return self.head(h)


def class_weights(labels: np.ndarray, k: int = 5, power: float = 0.5) -> np.ndarray:
    """Inverse-frequency class weights raised to ``power`` (0 = none, 1 = full)."""
    counts = np.bincount(labels, minlength=k).astype(np.float64)
    w = np.where(counts > 0, (counts.sum() / (k * np.maximum(counts, 1))) ** power, 0.0)
    return w.astype(np.float32)


def patient_channels(beats: BeatSet) -> np.ndarray:
    """Two-channel input: the beat and the beat minus its record's median beat.

    The second channel is label-free patient normalisation (phase 2): it shows
    the network how a beat *differs from this patient's usual beat*.
    """
    out = np.empty((len(beats.labels), 2, beats.waves.shape[1]), dtype=np.float32)
    out[:, 0] = beats.waves
    for r in np.unique(beats.records):
        m = beats.records == r
        out[m, 1] = beats.waves[m] - np.median(beats.waves[m], axis=0)
    return out


def _inputs(beats: BeatSet, template: bool) -> torch.Tensor:
    return torch.from_numpy(patient_channels(beats) if template else beats.waves)


def train_cnn(train: BeatSet, *, epochs: int = 12, batch: int = 256, lr: float = 1e-3,
              seed: int = 0, use_rr: bool = True, weight_power: float = 0.5,
              template: bool = False) -> BeatCNN:
    """Train a :class:`BeatCNN` with Adam and weighted cross-entropy (fixed epochs).

    ``template=True`` adds the patient-normalised second channel (:func:`patient_channels`).
    """
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = BeatCNN(use_rr=use_rr, in_channels=2 if template else 1)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    loss_fn = nn.CrossEntropyLoss(weight=torch.from_numpy(class_weights(train.labels, power=weight_power)))
    x = _inputs(train, template)
    r = torch.from_numpy(rr_inputs(train.rr))
    y = torch.from_numpy(train.labels)
    for _ in range(epochs):
        model.train()
        for b in np.array_split(rng.permutation(len(y)), max(1, len(y) // batch)):
            # Light augmentation: random amplitude scaling and additive noise.
            gain = (1 + 0.1 * torch.randn(len(b), *([1] * (x.dim() - 1))))
            xb = x[b] * gain + 0.02 * torch.randn_like(x[b])
            opt.zero_grad()
            loss_fn(model(xb, r[b]), y[b]).backward()
            opt.step()
        sched.step()
    return model


@torch.no_grad()
def predict(model: BeatCNN, beats: BeatSet, batch: int = 4096) -> np.ndarray:
    """Class predictions for ``beats``."""
    model.eval()
    x, r = _inputs(beats, model.trunk[0].in_channels == 2), torch.from_numpy(rr_inputs(beats.rr))
    return torch.cat([model(x[i:i + batch], r[i:i + batch]).argmax(1)
                      for i in range(0, len(x), batch)]).numpy()
