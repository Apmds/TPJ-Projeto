"""Narrow phase: exact overlap tests between pairs of shapes.

Every test returns None when the shapes don't overlap (just touching counts as
not overlapping), or `(normal, penetration)` where:
- `normal` is a unit vector pointing from the first shape towards the second,
- `penetration` is how far they overlap along `normal`.
Moving the first shape by -normal * penetration (or the second by +normal *
penetration) separates them.

Coordinates have y pointing down, as on screen.
"""
import math
from dataclasses import dataclass

from pygame import Vector2

from common.physics.body import RigidBody
from common.physics.shapes import Box, Circle

Hit = tuple[Vector2, float]

# Used when two centres are exactly equal and no direction can be computed.
FALLBACK_NORMAL = (1, 0)


@dataclass
class Contact:
    """Two overlapping bodies. `normal` points from `a` to `b`."""

    a: RigidBody
    b: RigidBody
    normal: Vector2
    penetration: float


def circle_circle(a: Circle, a_center, b: Circle, b_center) -> Hit | None:
    delta = Vector2(b_center) - Vector2(a_center)
    radii = a.radius + b.radius
    distance_squared = delta.length_squared()
    if distance_squared >= radii * radii:
        return None

    distance = math.sqrt(distance_squared)
    if distance == 0:
        return Vector2(FALLBACK_NORMAL), radii
    return delta / distance, radii - distance


def circle_box(circle: Circle, circle_center, box: Box, box_center) -> Hit | None:
    center = Vector2(circle_center)
    min_x, min_y, max_x, max_y = box.bounds(box_center)

    if min_x <= center.x <= max_x and min_y <= center.y <= max_y:
        return _circle_center_in_box(circle, center, min_x, min_y, max_x, max_y)

    closest = Vector2(min(max(center.x, min_x), max_x), min(max(center.y, min_y), max_y))
    delta = closest - center
    distance_squared = delta.length_squared()
    if distance_squared >= circle.radius * circle.radius:
        return None

    distance = math.sqrt(distance_squared)
    return delta / distance, circle.radius - distance


def _circle_center_in_box(circle: Circle, center: Vector2, min_x, min_y, max_x, max_y) -> Hit:
    # Push the circle out through the nearest face. The normal points from the
    # circle to the box, so it is opposite to the direction the circle leaves in.
    exits = (
        (center.x - min_x, (1, 0)),   # leave through the left face
        (max_x - center.x, (-1, 0)),  # right face
        (center.y - min_y, (0, 1)),   # top face
        (max_y - center.y, (0, -1)),  # bottom face
    )
    depth, normal = min(exits, key=lambda exit: exit[0])
    return Vector2(normal), depth + circle.radius


def box_box(a: Box, a_center, b: Box, b_center) -> Hit | None:
    delta = Vector2(b_center) - Vector2(a_center)
    overlap_x = a.half_w + b.half_w - abs(delta.x)
    overlap_y = a.half_h + b.half_h - abs(delta.y)
    if overlap_x <= 0 or overlap_y <= 0:
        return None

    # resolve along the axis that needs the smallest push
    if overlap_x <= overlap_y:
        return Vector2(1 if delta.x >= 0 else -1, 0), overlap_x
    return Vector2(0, 1 if delta.y >= 0 else -1), overlap_y


def collide(a: RigidBody, b: RigidBody) -> Contact | None:
    """Test two bodies' colliders. Layers and masks are not checked here."""
    shape_a, shape_b = a.collider.shape, b.collider.shape
    center_a = a.collider.center(a.position)
    center_b = b.collider.center(b.position)

    if isinstance(shape_a, Circle) and isinstance(shape_b, Circle):
        hit = circle_circle(shape_a, center_a, shape_b, center_b)
    elif isinstance(shape_a, Circle) and isinstance(shape_b, Box):
        hit = circle_box(shape_a, center_a, shape_b, center_b)
    elif isinstance(shape_a, Box) and isinstance(shape_b, Circle):
        hit = circle_box(shape_b, center_b, shape_a, center_a)
        if hit is not None:
            hit = (-hit[0], hit[1])
    elif isinstance(shape_a, Box) and isinstance(shape_b, Box):
        hit = box_box(shape_a, center_a, shape_b, center_b)
    else:
        raise TypeError(f"no collision test for {type(shape_a).__name__} and {type(shape_b).__name__}")

    if hit is None:
        return None
    normal, penetration = hit
    return Contact(a, b, normal, penetration)
