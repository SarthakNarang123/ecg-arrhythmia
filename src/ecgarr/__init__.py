"""ecgarr: ECG heartbeat classification on the MIT-BIH Arrhythmia Database.

Modules
-------
data          Record lists (de Chazal DS1/DS2), loading the MLII lead and annotations.
filters       Front-end filter design: baseline removal, band-pass, power-line notch.
pan_tompkins  Pan & Tompkins (1985) QRS detector, implemented from the paper.
detection     Scoring detected R peaks against reference annotations (Se / PPV).
aami          Mapping of MIT-BIH beat symbols to the AAMI EC57 classes N, S, V, F, Q.
beats         Beat segmentation and RR-interval computation.
features      Hand-crafted RR + morphology features for the gradient-boosting baseline.
cnn           A small 1D CNN (PyTorch) and its training loop.
metrics       Per-class sensitivity / PPV, macro-F1, confusion matrices.
"""

__version__ = "0.1.0"
