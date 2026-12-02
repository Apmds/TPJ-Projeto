"""Collision shapes. A shape has no position of its own: it is placed at a point
(the body's position plus the collider's offset) whenever it is used.

Coordinates are world units with y pointing down, as on screen.
"""
from dataclasses import dataclass

# (min_x, min_y, max_x, max_y)
Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class Circle:
    radius: float

    def __post_init__(self) -> None:
        if self.radius <= 0:
            raise ValueError("circle radius must be positive")

    def bounds(self, center) -> Bounds:
        x, y = center
        r = self.radius
        return (x - r, y - r, x + r, y + r)


@dataclass(frozen=True)
class Box:
    """Axis-aligned box (no rotation), described by its half width and half height."""

    half_w: float
    half_h: float

    def __post_init__(self) -> None:
        if self.half_w <= 0 or self.half_h <= 0:
            raise ValueError("box half extents must be positive")

    @classmethod
    def from_size(cls, size) -> "Box":
        width, height = size
        return cls(width / 2, height / 2)

    @property
    def size(self) -> tuple[float, float]:
        return (self.half_w * 2, self.half_h * 2)

    def bounds(self, center) -> Bounds:
        x, y = center
        return (x - self.half_w, y - self.half_h, x + self.half_w, y + self.half_h)


Shape = Circle | Box
