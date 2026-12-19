from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from math import hypot


@dataclass(slots=True, init=False)
class Vec2:
    """Small 2D vector for shared physics without pygame."""

    x: float
    y: float

    def __init__(self, x: float | Iterable[float] = 0.0, y: float | None = None) -> None:
        if y is None:
            if isinstance(x, (int, float)):
                y = 0.0
            else:
                try:
                    x, y = x
                except (TypeError, ValueError) as error:
                    raise ValueError("Vec2 needs two coordinates") from error
        self.x = float(x)
        self.y = float(y)

    def __iter__(self) -> Iterator[float]:
        yield self.x
        yield self.y

    def __len__(self) -> int:
        return 2

    def __getitem__(self, index: int) -> float:
        return (self.x, self.y)[index]

    def __bool__(self) -> bool:
        return self.x != 0 or self.y != 0

    def __add__(self, other: Iterable[float]) -> Vec2:
        other = Vec2(other)
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Iterable[float]) -> Vec2:
        other = Vec2(other)
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def __truediv__(self, scalar: float) -> Vec2:
        return Vec2(self.x / scalar, self.y / scalar)

    def __neg__(self) -> Vec2:
        return Vec2(-self.x, -self.y)

    def length_squared(self) -> float:
        return self.x * self.x + self.y * self.y

    def length(self) -> float:
        return hypot(self.x, self.y)

    def dot(self, other: Iterable[float]) -> float:
        other = Vec2(other)
        return self.x * other.x + self.y * other.y

    def normalize(self) -> Vec2:
        length = self.length()
        if length == 0:
            raise ValueError("cannot normalize a zero-length vector")
        return self / length

    def scale_to_length(self, length: float) -> None:
        current_length = self.length()
        if current_length == 0:
            raise ValueError("cannot scale a zero-length vector to a non-zero length")
        scale = length / current_length
        self.x *= scale
        self.y *= scale
