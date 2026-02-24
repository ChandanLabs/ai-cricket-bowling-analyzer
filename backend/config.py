"""
config.py — Biomechanical configuration for cricket fast bowling analysis.

All angle ranges are in degrees. Deviation scores are computed against
ideal ranges. Values sourced from sports biomechanics literature on
fast bowling technique (MCC coaching guidelines + peer-reviewed studies).
"""

from dataclasses import dataclass, field
from typing import Tuple


@dataclass(frozen=True)
class MetricRange:
    """Ideal min/max range and weight for a single biomechanical metric."""
    ideal_min: float
    ideal_max: float
    weight: float  # Contribution weight to overall score (all weights should sum to 1.0)
    description: str


@dataclass(frozen=True)
class BiomechanicsConfig:
    """Full configuration for the scoring and feedback engine."""

    # Elbow angle at release (shoulder-elbow-wrist)
    # Ideal range: near-extension for max power transfer
    elbow_angle: MetricRange = field(default_factory=lambda: MetricRange(
        ideal_min=150.0,
        ideal_max=175.0,
        weight=0.30,
        description="Elbow extension angle at ball release"
    ))

    # Shoulder rotation relative to hip alignment (degrees)
    # Ideal: front-on or mixed action within safe range
    shoulder_rotation: MetricRange = field(default_factory=lambda: MetricRange(
        ideal_min=30.0,
        ideal_max=55.0,
        weight=0.25,
        description="Shoulder-to-hip rotation alignment"
    ))

    # Front leg knee angle at back-foot contact / release
    # Ideal: slight flex for shock absorption
    front_knee_angle: MetricRange = field(default_factory=lambda: MetricRange(
        ideal_min=155.0,
        ideal_max=175.0,
        weight=0.25,
        description="Front leg knee angle at release"
    ))

    # Spine tilt — lateral deviation from vertical (degrees)
    # Ideal: moderate side-on lean without excessive counter-rotation
    spine_tilt: MetricRange = field(default_factory=lambda: MetricRange(
        ideal_min=10.0,
        ideal_max=30.0,
        weight=0.20,
        description="Lateral spine tilt at release"
    ))

    # Injury risk thresholds (overall score bounds)
    injury_risk_low_threshold: float = 70.0    # score >= 70 → low risk
    injury_risk_moderate_threshold: float = 45.0  # score 45–70 → moderate risk
    # score < 45 → high risk

    # Confidence threshold below which a frame is skipped
    pose_confidence_threshold: float = 0.50

    # Rolling window size for release detection (frames)
    release_window_size: int = 15


# Singleton config instance
BOWLING_CONFIG = BiomechanicsConfig()
