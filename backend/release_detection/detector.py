"""
release_detection/detector.py — Rolling-window bowling release frame detection.

Identifies the exact video frame at which a fast bowler releases the ball
using two complementary heuristics operating on a sliding window:

Heuristic 1 — Wrist-over-Shoulder (geometric):
    The bowling wrist X-coordinate crosses the shoulder's X-coordinate,
    indicating the arm has swung through to the release point.

Heuristic 2 — Maximum Angular Velocity (kinematic):
    The elbow angle's rate of change peaks within the window, which
    corresponds to the arm extending fastest at ball release.

The detector waits until the window is full, then evaluates both
heuristics on every new frame.  Release is declared on the first
frame where either heuristic fires.
"""

import logging
from collections import deque
from typing import Deque, Optional

from models.schemas import BowlingPhase, PoseFrame
from utils.vector_math import calculate_angle, angular_velocity
from vision.pose_processor import get_joint_point
from config import BOWLING_CONFIG

logger = logging.getLogger(__name__)


class ReleaseDetector:
    """
    Stateful rolling-window detector for bowling release frames.

    Usage:
        detector = ReleaseDetector()
        for frame in frames:
            result = detector.update(frame)
            if result.phase == BowlingPhase.RELEASE:
                # process release
    """

    def __init__(
        self,
        window_size: Optional[int] = None,
        fps: float = 30.0,
    ) -> None:
        """
        Args:
            window_size: Number of frames in the rolling buffer.
                         Defaults to BOWLING_CONFIG.release_window_size.
            fps:         Assumed capture frame rate — used for angular-velocity
                         calculations. Adjust to match your Stream capture rate.
        """
        self._window: int = window_size or BOWLING_CONFIG.release_window_size
        self._fps: float = fps
        self._frame_buffer: Deque[PoseFrame] = deque(maxlen=self._window)
        self._elbow_angles: Deque[float] = deque(maxlen=self._window)
        self._release_fired: bool = False

    # ── Public API ──────────────────────────────────────────────────────────

    def reset(self) -> None:
        """Reset detector state for a new analysis session."""
        self._frame_buffer.clear()
        self._elbow_angles.clear()
        self._release_fired = False
        logger.debug("ReleaseDetector reset.")

    def update(self, frame: PoseFrame) -> PoseFrame:
        """
        Ingest a new pose frame and return it with phase label updated.

        If release is detected, the returned frame will have
        ``phase = BowlingPhase.RELEASE``.  Subsequent frames are labelled
        FOLLOW_THROUGH.

        Args:
            frame: A high-confidence PoseFrame to analyse.

        Returns:
            The same PoseFrame with its ``phase`` field updated.
        """
        if not frame.is_high_confidence:
            frame.phase = BowlingPhase.UNKNOWN
            return frame

        # Track elbow angle for kinematic heuristic
        angle = self._compute_bowling_elbow_angle(frame)
        if angle is not None:
            self._elbow_angles.append(angle)

        self._frame_buffer.append(frame)

        if self._release_fired:
            frame = frame.model_copy(update={"phase": BowlingPhase.FOLLOW_THROUGH})
            return frame

        # Classify as run-up until window fills
        if len(self._frame_buffer) < self._window:
            frame = frame.model_copy(update={"phase": BowlingPhase.RUN_UP})
            return frame

        # Evaluate release heuristics
        if self._wrist_over_shoulder(frame) or self._peak_angular_velocity():
            self._release_fired = True
            frame = frame.model_copy(update={"phase": BowlingPhase.RELEASE})
            logger.info(f"🏏 Release detected at frame {frame.frame_id}")
            return frame

        frame = frame.model_copy(update={"phase": BowlingPhase.LOAD})
        return frame

    @property
    def release_fired(self) -> bool:
        """True after release has been detected in this session."""
        return self._release_fired

    # ── Private helpers ─────────────────────────────────────────────────────

    def _compute_bowling_elbow_angle(self, frame: PoseFrame) -> Optional[float]:
        """
        Compute the right-arm elbow angle (Shoulder→Elbow→Wrist) from a frame.

        Returns None if any required joint is missing.
        """
        shoulder = get_joint_point(frame.keypoints, "right_shoulder")
        elbow    = get_joint_point(frame.keypoints, "right_elbow")
        wrist    = get_joint_point(frame.keypoints, "right_wrist")

        if not all([shoulder, elbow, wrist]):
            return None

        try:
            return calculate_angle(shoulder, elbow, wrist)
        except ValueError as exc:
            logger.debug(f"Angle calculation skipped: {exc}")
            return None

    def _wrist_over_shoulder(self, frame: PoseFrame) -> bool:
        """
        Geometric heuristic: the bowling wrist's X-coordinate has crossed
        (is less than or equal to, for a right-arm bowler) the right
        shoulder's X-coordinate.  Pixel X increases left-to-right.

        A right-arm bowler releases when the wrist sweeps past the shoulder.
        We detect this as wrist.x <= shoulder.x (wrist now on "release side").

        Returns True if the wrist-over-shoulder condition is met.
        """
        shoulder = get_joint_point(frame.keypoints, "right_shoulder")
        wrist    = get_joint_point(frame.keypoints, "right_wrist")

        if shoulder is None or wrist is None:
            return False

        # Wrist must be ahead of (or at) shoulder on the horizontal axis
        return wrist[0] <= shoulder[0]

    def _peak_angular_velocity(self) -> bool:
        """
        Kinematic heuristic: check if the most recent elbow angle change
        represents the peak within the current rolling window.

        We look for the index of maximum *decrease* in elbow angle
        (arm extending fastest) and check if it's the most recent frame.
        A decrease in angle means the arm is elbow-extending at release.

        Returns True if current frame has the maximum angular-velocity
        magnitude in the rolling window.
        """
        angles = list(self._elbow_angles)
        if len(angles) < 3:
            return False

        dt = 1.0 / self._fps
        velocities = [
            abs(angular_velocity(angles[i - 1], angles[i], dt))
            for i in range(1, len(angles))
        ]

        if not velocities:
            return False

        max_idx = velocities.index(max(velocities))
        # Fire if the peak velocity is the last or second-to-last entry
        return max_idx >= len(velocities) - 2
