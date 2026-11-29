"""Loading MIT-BIH records and the standard record splits.

The MIT-BIH Arrhythmia Database has 48 half-hour, two-channel ambulatory ECG
records digitised at 360 Hz. We use only the modified limb lead II (``MLII``)
because it is present in 46/48 records and is the lead used by de Chazal et al.
(2004). Records 102 and 104 lack MLII; those two plus 107 and 217 contain paced
beats and are excluded from classification, following AAMI EC57 practice.

Inter-patient split (de Chazal et al. 2004)
-------------------------------------------
The remaining 44 records are split into two sets of 22 with roughly matched
class proportions, such that **no patient appears in both** training (DS1) and
test (DS2). This is the only honest way to estimate how a classifier performs
on a new patient: a random beat-level split puts beats from the same patient,
recorded seconds apart, on both sides, and lets a model memorise per-patient
morphology.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

#: Training set of the de Chazal inter-patient split.
DS1: Final[tuple[int, ...]] = (
    101, 106, 108, 109, 112, 114, 115, 116, 118, 119, 122,
    124, 201, 203, 205, 207, 208, 209, 215, 220, 223, 230,
)

#: Test set of the de Chazal inter-patient split.
DS2: Final[tuple[int, ...]] = (
    100, 103, 105, 111, 113, 117, 121, 123, 200, 202, 210,
    212, 213, 214, 219, 221, 222, 228, 231, 232, 233, 234,
)

#: Records with paced beats; excluded from classification (but kept for detection).
PACED: Final[tuple[int, ...]] = (102, 104, 107, 217)

#: All 48 records in the database.
ALL_RECORDS: Final[tuple[int, ...]] = tuple(sorted(DS1 + DS2 + PACED))

#: Sampling frequency of every MIT-BIH record (Hz).
FS: Final[int] = 360

DEFAULT_DATA_DIR: Final[Path] = Path(__file__).resolve().parents[2] / "data" / "mitdb"


@dataclass(frozen=True)
class Record:
    """One MIT-BIH record restricted to a single lead.

    Attributes
    ----------
    name:     Record number, e.g. ``100``.
    signal:   ECG in millivolts, shape ``(n_samples,)``, float64.
    fs:       Sampling frequency in Hz (always 360 for MIT-BIH).
    lead:     Name of the lead in ``signal`` (``"MLII"`` unless overridden).
    ann_samples:  Sample index of every annotation (beats *and* non-beats).
    ann_symbols:  Annotation symbol for each entry of ``ann_samples``.
    """

    name: int
    signal: np.ndarray
    fs: int
    lead: str
    ann_samples: np.ndarray
    ann_symbols: np.ndarray


def load_record(
    name: int,
    data_dir: Path | str = DEFAULT_DATA_DIR,
    lead: str = "MLII",
) -> Record:
    """Read one record and its reference beat annotations (``.atr``).

    The lead is selected **by name**, not by channel index: in record 114 the
    two channels are swapped (MLII is channel 1), a common source of silent
    bugs. If the requested lead is missing (records 102 and 104 have no MLII)
    the first channel is returned and ``Record.lead`` says which one it is.
    """
    import wfdb  # imported lazily so the rest of the package works without it

    path = str(Path(data_dir) / str(name))
    rec = wfdb.rdrecord(path)
    ann = wfdb.rdann(path, "atr")
    names = list(rec.sig_name)
    ch = names.index(lead) if lead in names else 0
    signal = np.asarray(rec.p_signal[:, ch], dtype=np.float64)
    return Record(
        name=name,
        signal=signal,
        fs=int(rec.fs),
        lead=names[ch],
        ann_samples=np.asarray(ann.sample, dtype=np.int64),
        ann_symbols=np.asarray(ann.symbol),
    )
