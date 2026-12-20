from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Union


def _half(value: int) -> int:
    """value / 2 rounded toward zero, like C int division (pygame's center math)."""
    return -(-value // 2) if value < 0 else value // 2


def _rect_values(args: tuple) -> tuple[int, int, int, int]:
    """x, y, w, h from any form pygame.Rect accepts."""
    if len(args) == 4:
        x, y, w, h = args
    elif len(args) == 2:
        try:
            (x, y), (w, h) = args
        except (TypeError, ValueError) as error:
            raise TypeError("Rect needs (x, y), (w, h)") from error
    elif len(args) == 1:
        obj = args[0]
        if isinstance(obj, Rect):
            return obj.x, obj.y, obj.w, obj.h
        try:
            values = tuple(obj)
        except TypeError:
            # objects with a `rect` attribute, like sprites
            rect = getattr(obj, "rect", None)
            if rect is None:
                raise TypeError(f"cannot make a Rect from {obj!r}") from None
            return _rect_values((rect() if callable(rect) else rect,))
        if len(values) not in (2, 4):
            raise TypeError(f"cannot make a Rect from {obj!r}")
        return _rect_values(values)
    else:
        raise TypeError("Rect needs x, y, w, h")
    return int(x), int(y), int(w), int(h)


def _point(args: tuple) -> tuple[float, float]:
    """(x, y) from either two numbers or one pair."""
    if len(args) == 1:
        args = tuple(args[0])
    if len(args) != 2:
        raise TypeError("expected two coordinates")
    return args[0], args[1]


@dataclass(slots=True, init=False, eq=False)
class Rect:
    """Integer rectangle without pygame. Behaves like pygame.Rect (negative sizes
    included), and pygame accepts it anywhere it takes a rect."""

    x: int
    y: int
    w: int
    h: int

    def __init__(self, *args) -> None:
        self.x, self.y, self.w, self.h = _rect_values(args)

    # ------------------------------------------------------------ sequence

    def __iter__(self) -> Iterator[int]:
        yield self.x
        yield self.y
        yield self.w
        yield self.h

    def __len__(self) -> int:
        return 4

    def __getitem__(self, index):
        return (self.x, self.y, self.w, self.h)[index]

    def __bool__(self) -> bool:
        return self.w != 0 and self.h != 0

    def __eq__(self, other: object) -> bool:
        try:
            return tuple(self) == _rect_values((other,))
        except TypeError:
            return NotImplemented

    __hash__ = None  # mutable, like pygame.Rect

    def copy(self) -> Rect:
        return Rect(self)

    # ---------------------------------------------------------- attributes

    @property
    def width(self) -> int:
        return self.w

    @width.setter
    def width(self, value: int) -> None:
        self.w = int(value)

    @property
    def height(self) -> int:
        return self.h

    @height.setter
    def height(self, value: int) -> None:
        self.h = int(value)

    @property
    def size(self) -> tuple[int, int]:
        return self.w, self.h

    @size.setter
    def size(self, value: Iterable[float]) -> None:
        self.w, self.h = (int(v) for v in value)

    @property
    def left(self) -> int:
        return self.x

    @left.setter
    def left(self, value: int) -> None:
        self.x = int(value)

    @property
    def top(self) -> int:
        return self.y

    @top.setter
    def top(self, value: int) -> None:
        self.y = int(value)

    @property
    def right(self) -> int:
        return self.x + self.w

    @right.setter
    def right(self, value: int) -> None:
        self.x = int(value) - self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @bottom.setter
    def bottom(self, value: int) -> None:
        self.y = int(value) - self.h

    @property
    def centerx(self) -> int:
        return self.x + _half(self.w)

    @centerx.setter
    def centerx(self, value: int) -> None:
        self.x = int(value) - _half(self.w)

    @property
    def centery(self) -> int:
        return self.y + _half(self.h)

    @centery.setter
    def centery(self, value: int) -> None:
        self.y = int(value) - _half(self.h)

    @property
    def topleft(self) -> tuple[int, int]:
        return self.left, self.top

    @topleft.setter
    def topleft(self, value: Iterable[float]) -> None:
        self.left, self.top = value

    @property
    def topright(self) -> tuple[int, int]:
        return self.right, self.top

    @topright.setter
    def topright(self, value: Iterable[float]) -> None:
        self.right, self.top = value

    @property
    def bottomleft(self) -> tuple[int, int]:
        return self.left, self.bottom

    @bottomleft.setter
    def bottomleft(self, value: Iterable[float]) -> None:
        self.left, self.bottom = value

    @property
    def bottomright(self) -> tuple[int, int]:
        return self.right, self.bottom

    @bottomright.setter
    def bottomright(self, value: Iterable[float]) -> None:
        self.right, self.bottom = value

    @property
    def midtop(self) -> tuple[int, int]:
        return self.centerx, self.top

    @midtop.setter
    def midtop(self, value: Iterable[float]) -> None:
        self.centerx, self.top = value

    @property
    def midleft(self) -> tuple[int, int]:
        return self.left, self.centery

    @midleft.setter
    def midleft(self, value: Iterable[float]) -> None:
        self.left, self.centery = value

    @property
    def midbottom(self) -> tuple[int, int]:
        return self.centerx, self.bottom

    @midbottom.setter
    def midbottom(self, value: Iterable[float]) -> None:
        self.centerx, self.bottom = value

    @property
    def midright(self) -> tuple[int, int]:
        return self.right, self.centery

    @midright.setter
    def midright(self, value: Iterable[float]) -> None:
        self.right, self.centery = value

    @property
    def center(self) -> tuple[int, int]:
        return self.centerx, self.centery

    @center.setter
    def center(self, value: Iterable[float]) -> None:
        self.centerx, self.centery = value

    # ------------------------------------------------------------- queries

    def collidepoint(self, *point) -> bool:
        px, py = _point(point)
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def colliderect(self, *other) -> bool:
        ox, oy, ow, oh = _rect_values(other)
        if self.w == 0 or self.h == 0 or ow == 0 or oh == 0:
            return False
        return (
            min(self.x, self.x + self.w) < max(ox, ox + ow)
            and min(self.y, self.y + self.h) < max(oy, oy + oh)
            and max(self.x, self.x + self.w) > min(ox, ox + ow)
            and max(self.y, self.y + self.h) > min(oy, oy + oh)
        )

    def contains(self, *other) -> bool:
        ox, oy, ow, oh = _rect_values(other)
        return (
            self.x <= ox
            and self.y <= oy
            and self.x + self.w >= ox + ow
            and self.y + self.h >= oy + oh
            and self.x + self.w > ox
            and self.y + self.h > oy
        )

    # ------------------------------------------------------ new rectangles

    def move(self, *offset) -> Rect:
        dx, dy = _point(offset)
        return Rect(self.x + int(dx), self.y + int(dy), self.w, self.h)

    def inflate(self, *amount) -> Rect:
        dx, dy = (int(v) for v in _point(amount))
        return Rect(self.x - _half(dx), self.y - _half(dy), self.w + dx, self.h + dy)

    def clip(self, *other) -> Rect:
        """The overlap with `other`, or a 0-size rect at our position."""
        a = (self.x, self.y, self.w, self.h)
        b = _rect_values(other)
        if min(a[2], a[3], b[2], b[3]) <= 0:
            return Rect(self.x, self.y, 0, 0)
        x = _clip_start(a[0], a[2], b[0], b[2])
        y = _clip_start(a[1], a[3], b[1], b[3])
        if x is None or y is None:
            return Rect(self.x, self.y, 0, 0)
        right = _clip_end(a[0], a[2], b[0], b[2])
        bottom = _clip_end(a[1], a[3], b[1], b[3])
        if right is None or bottom is None:
            return Rect(self.x, self.y, 0, 0)
        return Rect(x, y, right - x, bottom - y)

    def union(self, *other) -> Rect:
        ox, oy, ow, oh = _rect_values(other)
        x, y = min(self.x, ox), min(self.y, oy)
        return Rect(x, y, max(self.x + self.w, ox + ow) - x, max(self.y + self.h, oy + oh) - y)

    def clamp(self, *other) -> Rect:
        """Moved to be inside `other`, or centered on it when too big."""
        ox, oy, ow, oh = _rect_values(other)
        return Rect(_clamp_start(self.x, self.w, ox, ow), _clamp_start(self.y, self.h, oy, oh), self.w, self.h)

    # ------------------------------------------------------------ in place

    def move_ip(self, *offset) -> None:
        self.x, self.y = self.move(*offset).topleft

    def inflate_ip(self, *amount) -> None:
        self.x, self.y, self.w, self.h = self.inflate(*amount)

    def union_ip(self, *other) -> None:
        self.x, self.y, self.w, self.h = self.union(*other)

    def clamp_ip(self, *other) -> None:
        self.x, self.y = self.clamp(*other).topleft

    def normalize(self) -> None:
        """Flip negative sizes, keeping the same area."""
        if self.w < 0:
            self.x, self.w = self.x + self.w, -self.w
        if self.h < 0:
            self.y, self.h = self.y + self.h, -self.h


# One axis of pygame's clip/clamp. `a`/`b` are start positions, `a_len`/`b_len` sizes.

def _clip_start(a: int, a_len: int, b: int, b_len: int) -> int | None:
    if b <= a < b + b_len:
        return a
    if a <= b < a + a_len:
        return b
    return None


def _clip_end(a: int, a_len: int, b: int, b_len: int) -> int | None:
    if b < a + a_len <= b + b_len:
        return a + a_len
    if a < b + b_len <= a + a_len:
        return b + b_len
    return None


def _clamp_start(a: int, a_len: int, b: int, b_len: int) -> int:
    if a_len >= b_len:
        return b + _half(b_len) - _half(a_len)
    if a < b:
        return b
    if a + a_len > b + b_len:
        return b + b_len - a_len
    return a


# Anything Rect() accepts.
RectLike = Union[Rect, tuple[float, float, float, float], tuple[Iterable[float], Iterable[float]]]
