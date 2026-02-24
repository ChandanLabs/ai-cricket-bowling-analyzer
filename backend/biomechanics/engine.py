"""
biomechanics/engine.py — Computes biomechanical metrics at the release frame.

All four core metrics are derived from the named joint positions in a
PoseFrame using vector angle mathematics.  The engine is stateless and
can be called per-release without maintaining history.
"""

import logging
import math
from typing import Optional

from models.schemas import BiomechanicsMetrics, PoseFrame
from utils.vector_math import calculate_angle
from vision.pose_processor import get_joint_point

logger = logging.getLogger(__name__)


class BiomechanicsEngine:
    """
    Computes cricket bowling biomechanical metrics at the moment of release.

    All computed angles are in degrees.
    """

    # ── Public API ──────────────────────────────────────────────────────────

    def compute(self, frame: PoseFrame) -> BiomechanicsMetrics:
        """
        Compute all biomechanical metrics from the release-frame pose.

        Args:
            frame: A PoseFrame at the detected release moment.

        Returns:
            BiomechanicsMetrics populated with available angles.
            Missing joints produce None for the corresponding metric.
        """
        return BiomechanicsMetrics(
            elbow_angle=self._elbow_angle(frame),
            shoulder_rotation=self._shoulder_rotation(frame),
            front_knee_angle=self._front_knee_angle(frame),
            spine_tilt=self._spine_tilt(frame),
            release_frame_id=frame.frame_id,
        )

    # ── Private metric calculators ───────────────────────────────────────────

    def _elbow_angle(self, frame: PoseFrame) -> Optional[float]:
        """
        Elbow extension angle — Shoulder → Elbow → Wrist.

        A fully extended arm scores ~180°.  Elite fast bowlers typically
        release at 150–175°.  Values below 140° indicate excessive flexion.
        """
        shoulder = get_joint_point(frame.keypoints, "right_shoulder")
        elbow    = get_joint_point(frame.keypoints, "right_elbow")
        wrist    = get_joint_point(frame.keypoints, "right_wrist")

        return self._safe_angle("elbow_angle", shoulder, elbow, wrist)

    def _shoulder_rotation(self, frame: PoseFrame) -> Optional[float]:
        """
        Shoulder-to-hip rotation — angle between the shoulder line and hip line.

        Computed as the angle between the vector (left_shoulder→right_shoulder)
        and the vector (left_hip→right_hip).  Values ~0° indicate perfect
        square-on, higher values indicate open chest (front-on action).

        Elite mixed-action bowlers typically measure 30–55°.
        """
        ls = get_joint_point(frame.keypoints, "left_shoulder")
        rs = get_joint_point(frame.keypoints, "right_shoulder")
        lh = get_joint_point(frame.keypoints, "left_hip")
        rh = get_joint_point(frame.keypoints, "right_hip")

        if not all([ls, rs, lh, rh]):
            logger.debug("shoulder_rotation: missing joints")
            return None

        # Direction vectors along shoulder line and hip line
        shoulder_vec = (rs[0] - ls[0], rs[1] - ls[1])
        hip_vec      = (rh[0] - lh[0], rh[1] - lh[1])

        try:
            dot = shoulder_vec[0] * hip_vec[0] + shoulder_vec[1] * hip_vec[1]
            mag_s = math.sqrt(shoulder_vec[0] ** 2 + shoulder_vec[1] ** 2)
            mag_h = math.sqrt(hip_vec[0] ** 2 + hip_vec[1] ** 2)

            if mag_s < 1e-9 or mag_h < 1e-9:
                return None

            cos_theta = max(-1.0, min(1.0, dot / (mag_s * mag_h)))
            return math.degrees(math.acos(cos_theta))
        except Exception as exc:
            logger.warning(f"shoulder_rotation calculation error: {exc}")
            return None

    def _front_knee_angle(self, frame: PoseFrame) -> Optional[float]:
        """
        Front leg knee angle — Left Hip → Left Knee → Left Ankle.

        The front (non-bowling) leg should be nearly straight at release
        (155–175°).  Excessive flex increases injury risk; full lock-out
        risks knee strain.
        """
        hip   = get_joint_point(frame.keypoints, "left_hip")
        knee  = get_joint_point(frame.keypoints, "left_knee")
        ankle = get_joint_point(frame.keypoints, "left_ankle")

        return self._safe_angle("front_knee_angle", hip, knee, ankle)

    def _spine_tilt(self, frame: PoseFrame) -> Optional[float]:
        """
        Lateral spine tilt — angle between the mid-shoulder midpoint–mid-hip
        line and the vertical axis (pointing straight up in image space).

        Computed as the deviation of the torso vector from vertical.
        Ideal fast-bowling lateral lean is 10–30°.
        Values > 35° indicate excessive counter-rotation risk.
        """
        ls = get_joint_point(frame.keypoints, "left_shoulder")
        rs = get_joint_point(frame.keypoints, "right_shoulder")
        lh = get_joint_point(frame.keypoints, "left_hip")
        rh = get_joint_point(frame.keypoints, "right_hip")

        if not all([ls, rs, lh, rh]):
            logger.debug("spine_tilt: missing joints")
            return None

        # Midpoints
        mid_shoulder = ((ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2)
        mid_hip      = ((lh[0] + rh[0]) / 2, (lh[1] + rh[1]) / 2)

        # Torso vector (hip → shoulder, upward in body space)
        torso_vec = (
            mid_shoulder[0] - mid_hip[0],
            mid_shoulder[1] - mid_hip[1],
        )

        # Vertical reference (pointing up in image space; negative Y in pixels)
        vertical_vec = (0.0, -1.0)

        try:
            dot = torso_vec[0] * vertical_vec[0] + torso_vec[1] * vertical_vec[1]
            mag = math.sqrt(torso_vec[0] ** 2 + torso_vec[1] ** 2)

            if mag < 1e-9:
                return None

            cos_theta = max(-1.0, min(1.0, dot / mag))
            return math.degrees(math.acos(cos_theta))
        except Exception as exc:
            logger.warning(f"spine_tilt calculation error: {exc}")
            return None

    # ── Helper ───────────────────────────────────────────────────────────────

    @staticmethod
    def _safe_angle(
        metric_name: str,
        a: Optional[tuple],
        b: Optional[tuple],
        c: Optional[tuple],
    ) -> Optional[float]:
        """
        Safely compute the angle at joint B with full None-guard and logging.

        Args:
            metric_name: Human-readable name for log messages.
            a, b, c:     Joint (x, y) tuples or None.

        Returns:
            Angle in degrees, or None if inputs are invalid.
        """
        if not all([a, b, c]):
            missing = [n for n, v in zip("abc", [a, b, c]) if v is None]
            logger.debug(f"{metric_name}: missing joints {missing}")
            return None
        try:
            return calculate_angle(a, b, c)
        except ValueError as exc:
            logger.warning(f"{metric_name} angle error: {exc}")
            return None
