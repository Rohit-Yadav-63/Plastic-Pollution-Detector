"""
Backwards-compatible service alias module.
Delegates directly to PlasticDetector in detector.py.
"""

from .detector import (
    BOX_DISPLAY_LABELS,
    CLASS_COLORS_BGR,
    PLASTIC_CLASS_MAP,
    PlasticDetector,
)

YOLOAnalyzer = PlasticDetector

__all__ = [
    "PlasticDetector",
    "YOLOAnalyzer",
    "PLASTIC_CLASS_MAP",
    "BOX_DISPLAY_LABELS",
    "CLASS_COLORS_BGR",
]
