"""
vision/pose_processor.py — YOLO Pose frame extraction and joint mapping.

Wraps raw Ultralytics YOLO keypoint output into structured PoseFrame
objects. Only processes the highest-confidence person per frame.

COCO 17-keypoint index reference:
  0=nose, 1=left_eye, 2=right_eye, 3=left_ear, 4=right_ear,
  5=left_shoulder, 6=right_shoulder, 7=left_elbow, 8=right_elbow,
  9=left_wrist, 10=right_wrist, 11=left_hip, 12=right_hip,
  13=left_knee, 14=right_knee, 15=left_ankle, 16=right_ankle
"""

import logging
from typing import Optional, Tuple

import numpy as np

from models.schemas import (
    BowlingPhase,
    JointCoordinate,
    PoseFrame,
    PoseKeypoints,
)
from config import BOWLING_CONFIG

logger = logging.getLogger(__name__)

# COCO keypoint index → attribute name in PoseKeypoints
COCO_INDEX_MAP: dict[int, str] = {
    0: "nose",
    5: "left_shoulder",
    6: "right_shoulder",
    7: "left_elbow",
    8: "right_elbow",
    9: "left_wrist",
    10: "right_wrist",
    11: "left_hip",
    12: "right_hip",
    13: "left_knee",
    14: "right_knee",
    15: "left_ankle",
    16: "right_ankle",
}


def _build_joint(
    xy: np.ndarray,
    conf: float,
    threshold: float,
) -> Optional[JointCoordinate]:
    """
    Build a JointCoordinate if confidence exceeds threshold, else return None.

    Args:
        xy:        (2,) array with [x, y] pixel coordinates.
        conf:      Detection confidence score [0, 1].
        threshold: Minimum confidence to accept the joint.

    Returns:
        JointCoordinate or None.
    """
    if conf < threshold:
        return None
    return JointCoordinate(x=float(xy[0]), y=float(xy[1]), confidence=float(conf))


def extract_pose_frame(
    raw_keypoints: np.ndarray,
    raw_confidences: np.ndarray,
    frame_id: int,
    timestamp_ms: float,
    confidence_threshold: Optional[float] = None,
) -> PoseFrame:
    """
    Convert raw YOLO keypoint arrays to a structured PoseFrame.

    Args:
        raw_keypoints:    Numpy array of shape (17, 2) — pixel (x, y) per joint.
        raw_confidences:  Numpy array of shape (17,)  — confidence per joint.
        frame_id:         Sequential frame counter.
        timestamp_ms:     Frame timestamp in milliseconds.
        confidence_threshold: Override for minimum joint confidence.

    Returns:
        PoseFrame with named joints populated above the confidence threshold.
    """
    threshold = confidence_threshold or BOWLING_CONFIG.pose_confidence_threshold

    joints: dict[str, Optional[JointCoordinate]] = {}
    for idx, attr_name in COCO_INDEX_MAP.items():
        if idx < len(raw_keypoints):
            joints[attr_name] = _build_joint(
                raw_keypoints[idx],
                raw_confidences[idx],
                threshold,
            )
        else:
            joints[attr_name] = None

    keypoints = PoseKeypoints(**joints)

    # Overall confidence = mean of available joints
    valid_confs = [c for c in raw_confidences if c >= threshold]
    overall_conf = float(np.mean(valid_confs)) if valid_confs else 0.0
    is_high_conf = overall_conf >= threshold and len(valid_confs) >= 8

    return PoseFrame(
        frame_id=frame_id,
        timestamp_ms=timestamp_ms,
        keypoints=keypoints,
        overall_confidence=overall_conf,
        is_high_confidence=is_high_conf,
        phase=BowlingPhase.UNKNOWN,
    )


def select_primary_person(
    results_list: list,
) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """
    From a YOLO results list (one per detection), pick the person
    with the highest mean keypoint confidence (assumed to be the bowler).

    Args:
        results_list: List of YOLO result objects from model inference.

    Returns:
        Tuple of (keypoints_xy, confidences) arrays, or None if no person detected.
    """
    best_conf = -1.0
    best_kps: Optional[np.ndarray] = None
    best_confs: Optional[np.ndarray] = None

    for result in results_list:
        if result.keypoints is None or len(result.keypoints.xy) == 0:
            continue
        for person_idx in range(len(result.keypoints.xy)):
            kps = result.keypoints.xy[person_idx].cpu().numpy()     # (17, 2)
            confs = result.keypoints.conf[person_idx].cpu().numpy()  # (17,)
            mean_conf = float(np.mean(confs))
            if mean_conf > best_conf:
                best_conf = mean_conf
                best_kps = kps
                best_confs = confs

    if best_kps is None or best_confs is None:
        return None
    return best_kps, best_confs


def get_joint_point(keypoints: PoseKeypoints, joint_name: str) -> Optional[Tuple[float, float]]:
    """
    Safely retrieve an (x, y) tuple from a named joint in PoseKeypoints.

    Args:
        keypoints:  Populated PoseKeypoints object.
        joint_name: Attribute name (e.g. "right_elbow").

    Returns:
        (x, y) float tuple or None if joint not available.
    """
    joint: Optional[JointCoordinate] = getattr(keypoints, joint_name, None)
    if joint is None:
        return None
    return (joint.x, joint.y)
