"""
scoring/engine.py — Config-driven scoring and injury risk assessment.

Translates raw biomechanical angles into normalised scores (0–100) by
computing deviation from ideal ranges defined in config.py.  An overall
weighted score and an injury-risk classification are derived from the
per-metric scores.

Scoring formula for each metric:
    If value is within [ideal_min, ideal_max]: score = 100
    Else: score = max(0, 100 - k * deviation)
        where deviation = distance from nearest ideal boundary
        and k = 100 / (0.5 * ideal_range)  (half range = zero score)
"""

import logging
from typing import Optional

from config import BOWLING_CONFIG, BiomechanicsConfig, MetricRange
from models.schemas import (
    BiomechanicsMetrics,
    InjuryRisk,
    MetricScore,
    ScoringResult,
)

logger = logging.getLogger(__name__)


def _score_metric(
    value: Optional[float],
    metric_range: MetricRange,
) -> MetricScore:
    """
    Compute the normalised score (0–100) for a single metric.

    Args:
        value:        Measured angle in degrees, or None if unavailable.
        metric_range: Ideal min/max and weight from config.

    Returns:
        MetricScore with raw value, deviation, and normalised score.
    """
    ideal_min = metric_range.ideal_min
    ideal_max = metric_range.ideal_max
    ideal_span = ideal_max - ideal_min

    if value is None:
        # If joint was not detected, give a neutral mid-range score
        logger.debug(f"Metric value None — assigning neutral score 50.")
        return MetricScore(
            raw_value=None,
            ideal_min=ideal_min,
            ideal_max=ideal_max,
            score=50.0,
            deviation=0.0,
        )

    # Compute deviation from nearest ideal boundary
    if ideal_min <= value <= ideal_max:
        deviation = 0.0
        score = 100.0
    elif value < ideal_min:
        deviation = ideal_min - value
        # k: how fast score drops per degree outside range
        # At (ideal_min - 0.5 * span), score = 0
        k = 100.0 / max(0.5 * ideal_span, 1.0)
        score = max(0.0, 100.0 - k * deviation)
    else:  # value > ideal_max
        deviation = value - ideal_max
        k = 100.0 / max(0.5 * ideal_span, 1.0)
        score = max(0.0, 100.0 - k * deviation)

    return MetricScore(
        raw_value=value,
        ideal_min=ideal_min,
        ideal_max=ideal_max,
        score=round(score, 2),
        deviation=round(deviation, 2),
    )


def _derive_grade(score: float) -> str:
    """Convert an overall score to a letter grade."""
    if score >= 90:
        return "A+"
    elif score >= 85:
        return "A"
    elif score >= 80:
        return "A−"
    elif score >= 75:
        return "B+"
    elif score >= 70:
        return "B"
    elif score >= 65:
        return "B−"
    elif score >= 60:
        return "C+"
    elif score >= 55:
        return "C"
    elif score >= 50:
        return "C−"
    elif score >= 45:
        return "D"
    else:
        return "F"


def _classify_injury_risk(overall_score: float, cfg: BiomechanicsConfig) -> InjuryRisk:
    """Classify injury risk based on the weighted overall score."""
    if overall_score >= cfg.injury_risk_low_threshold:
        return InjuryRisk.LOW
    elif overall_score >= cfg.injury_risk_moderate_threshold:
        return InjuryRisk.MODERATE
    else:
        return InjuryRisk.HIGH


class ScoringEngine:
    """
    Converts BiomechanicsMetrics into a ScoringResult using config-driven
    weighted scoring.

    Usage:
        engine = ScoringEngine()
        result = engine.score(metrics)
    """

    def __init__(self, config: Optional[BiomechanicsConfig] = None) -> None:
        self._cfg = config or BOWLING_CONFIG

    def score(self, metrics: BiomechanicsMetrics) -> ScoringResult:
        """
        Compute per-metric and overall scores from release-frame metrics.

        Args:
            metrics: BiomechanicsMetrics populated by the BiomechanicsEngine.

        Returns:
            ScoringResult with per-metric scores, overall score, injury risk, and grade.
        """
        elbow_score    = _score_metric(metrics.elbow_angle,    self._cfg.elbow_angle)
        shoulder_score = _score_metric(metrics.shoulder_rotation, self._cfg.shoulder_rotation)
        knee_score     = _score_metric(metrics.front_knee_angle,  self._cfg.front_knee_angle)
        spine_score    = _score_metric(metrics.spine_tilt,        self._cfg.spine_tilt)

        # Weighted overall score
        overall = (
            elbow_score.score    * self._cfg.elbow_angle.weight +
            shoulder_score.score * self._cfg.shoulder_rotation.weight +
            knee_score.score     * self._cfg.front_knee_angle.weight +
            spine_score.score    * self._cfg.spine_tilt.weight
        )
        overall = round(overall, 2)

        injury_risk = _classify_injury_risk(overall, self._cfg)
        grade = _derive_grade(overall)

        logger.info(
            f"Scoring complete — overall={overall:.1f} "
            f"risk={injury_risk.value} grade={grade}"
        )

        return ScoringResult(
            elbow_score=elbow_score,
            shoulder_score=shoulder_score,
            knee_score=knee_score,
            spine_score=spine_score,
            overall_score=overall,
            injury_risk=injury_risk,
            grade=grade,
        )
