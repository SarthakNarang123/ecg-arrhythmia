"""Mapping of MIT-BIH beat annotation symbols to the AAMI EC57 heartbeat classes.

ANSI/AAMI EC57 groups the 15+ MIT-BIH beat labels into five classes:

=====  ==============================  ===================================
Class  Meaning                         MIT-BIH symbols
=====  ==============================  ===================================
N      Normal / bundle branch block     N (normal), L (LBBB), R (RBBB),
       / escape (non-ectopic)           e (atrial escape), j (nodal escape)
S      Supraventricular ectopic        A (atrial premature), a (aberrated APC),
                                       J (nodal premature), S (SV premature)
V      Ventricular ectopic             V (PVC), E (ventricular escape)
F      Fusion of ventricular + normal  F
Q      Unknown / paced                 / (paced), f (fusion of paced+normal),
                                       Q (unclassifiable)
=====  ==============================  ===================================

This is the grouping used by de Chazal, O'Dwyer & Reilly (2004), "Automatic
classification of heartbeats using ECG morphology and heartbeat interval
features", IEEE Trans. Biomed. Eng. 51(7):1196-1206, and by most later work.

Annotation symbols that are *not* beats (rhythm changes ``+``, noise ``~``,
signal quality ``|``, comments ``"``, etc.) are not in the table and are
dropped before beat-level processing.
"""

from __future__ import annotations

from typing import Final

#: AAMI class names in the canonical order used for every confusion matrix.
AAMI_CLASSES: Final[tuple[str, ...]] = ("N", "S", "V", "F", "Q")

#: Integer label for each AAMI class (index into :data:`AAMI_CLASSES`).
CLASS_TO_INDEX: Final[dict[str, int]] = {c: i for i, c in enumerate(AAMI_CLASSES)}

#: MIT-BIH beat symbol -> AAMI class.
SYMBOL_TO_AAMI: Final[dict[str, str]] = {
    # N: non-ectopic
    "N": "N", "L": "N", "R": "N", "e": "N", "j": "N",
    # S: supraventricular ectopic
    "A": "S", "a": "S", "J": "S", "S": "S",
    # V: ventricular ectopic
    "V": "V", "E": "V",
    # F: fusion
    "F": "F",
    # Q: paced / unclassifiable
    "/": "Q", "f": "Q", "Q": "Q",
}

#: Every symbol that denotes a heartbeat (used for R-peak detector scoring).
BEAT_SYMBOLS: Final[frozenset[str]] = frozenset(SYMBOL_TO_AAMI)


def is_beat(symbol: str) -> bool:
    """Return True if ``symbol`` is a MIT-BIH *beat* annotation (vs. rhythm/noise)."""
    return symbol in BEAT_SYMBOLS


def symbol_to_class_index(symbol: str) -> int:
    """Map a MIT-BIH beat symbol to its AAMI class index (0=N ... 4=Q).

    Raises
    ------
    KeyError
        If ``symbol`` is not a beat annotation.
    """
    return CLASS_TO_INDEX[SYMBOL_TO_AAMI[symbol]]
