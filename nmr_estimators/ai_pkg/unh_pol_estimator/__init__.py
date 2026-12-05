"""Simulation-trained deuteron vector-polarization estimators (frozen): UNH data and UVA blind (tutorial) data."""
__version__ = "1.7.0"
from .estimator import UNHPolarizationEstimator, verify_manifest, MODES, CLASSES
from .regression import quality_score, quality_gate, regress_run
from .online import AIOnline
from .blind import BlindPolarizationEstimator
from .calibration import scale_from_reference, apply_scale_calibration

__all__ = ["UNHPolarizationEstimator", "verify_manifest", "quality_score", "quality_gate", "regress_run", "AIOnline", "BlindPolarizationEstimator", "scale_from_reference", "apply_scale_calibration", "MODES", "CLASSES"]
