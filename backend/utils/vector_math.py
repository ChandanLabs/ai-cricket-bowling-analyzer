"""
utils/vector_math.py — Vector and angle utility functions.

Provides pure, reusable math utilities for biomechanical calculations.
All functions operate on (x, y) tuples and are side-effect free.
"""

import math
from typing import Tuple

Point2D = Tuple[float, float]


def vector_from_points(origin: Point2D, target: Point2D) -> Tuple[float, float]:
    """
    Compute the vector from origin to target.

    Args:
        origin: Starting point (x, y).
        target: End point (x, y).

    Returns:
        Vector (dx, dy).
    """
    return (target[0] - origin[0], target[1] - origin[1])


def dot_product(v1: Tuple[float, float], v2: Tuple[float, float]) -> float:
    """
    Compute the dot product of two 2D vectors.

    Args:
        v1: First vector (dx, dy).
        v2: Second vector (dx, dy).

    Returns:
        Scalar dot product.
    """
    return v1[0] * v2[0] + v1[1] * v2[1]


def magnitude(v: Tuple[float, float]) -> float:
    """
    Compute the Euclidean magnitude of a 2D vector.

    Args:
        v: Vector (dx, dy).

    Returns:
        Scalar magnitude.
    """
    return math.sqrt(v[0] ** 2 + v[1] ** 2)


def calculate_angle(a: Point2D, b: Point2D, c: Point2D) -> float:
    """
    Calculate the angle in degrees at joint B formed by the line segments A-B and B-C.

    Uses the dot-product formula:
        cos(theta) = (BA · BC) / (|BA| * |BC|)

    Args:
        a: First point (the "from" end of the first limb segment).
        b: The joint vertex where the angle is measured.
        c: First point (the "from" end of the second limb segment).

    Returns:
        Angle at B in degrees [0, 180].

    Raises:
        ValueError: If either limb segment has zero length.
    """
    ba = vector_from_points(b, a)
    bc = vector_from_points(b, c)

    mag_ba = magnitude(ba)
    mag_bc = magnitude(bc)

    if mag_ba < 1e-9 or mag_bc < 1e-9:
        raise ValueError(
            f"Zero-length vector in angle calculation. "
            f"|BA|={mag_ba:.4f}, |BC|={mag_bc:.4f}. "
            "Points may be coincident."
        )

    cos_theta = dot_product(ba, bc) / (mag_ba * mag_bc)
    # Clamp to [-1, 1] to guard against floating-point errors
    cos_theta = max(-1.0, min(1.0, cos_theta))

    return math.degrees(math.acos(cos_theta))


def calculate_distance(p1: Point2D, p2: Point2D) -> float:
    """
    Compute Euclidean distance between two 2D points.

    Args:
        p1: First point (x, y).
        p2: Second point (x, y).

    Returns:
        Distance as a float.
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.sqrt(dx * dx + dy * dy)


def normalize_vector(v: Tuple[float, float]) -> Tuple[float, float]:
    """
    Normalize a 2D vector to unit length.

    Args:
        v: Input vector (dx, dy).

    Returns:
        Unit vector (dx, dy).

    Raises:
        ValueError: If the input vector has zero magnitude.
    """
    mag = magnitude(v)
    if mag < 1e-9:
        raise ValueError("Cannot normalize a zero-length vector.")
    return (v[0] / mag, v[1] / mag)


def angle_of_vector(v: Tuple[float, float]) -> float:
    """
    Compute the angle of a vector from the positive X-axis (in degrees).

    Args:
        v: Vector (dx, dy).

    Returns:
        Angle in degrees [-180, 180].
    """
    return math.degrees(math.atan2(v[1], v[0]))


def angular_velocity(
    angle_prev: float,
    angle_curr: float,
    delta_t_seconds: float
) -> float:
    """
    Compute angular velocity in degrees per second.

    Args:
        angle_prev: Angle at t-1 (degrees).
        angle_curr: Angle at t (degrees).
        delta_t_seconds: Time elapsed between frames.

    Returns:
        Angular velocity (degrees/second).
    """
    if delta_t_seconds <= 0:
        return 0.0
    return (angle_curr - angle_prev) / delta_t_seconds
