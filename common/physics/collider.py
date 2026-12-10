from enum import IntFlag

from pygame import Vector2

from common.physics.shapes import Bounds, Shape


class Layer(IntFlag):
    """What a collider is (its layer) and what it collides with (its mask)."""

    MAP = 1
    PLAYER = 2
    PROP = 4
    TRIGGER = 8
    BULLET = 16


class Collider:
    """The shape of a body, placed at the body's position plus `offset`.

    Two colliders interact only if each one's mask contains the other's layer.
    A trigger reports overlaps but never pushes anything.
    `owner` is the game object the collider belongs to (a player, a prop...).
    """

    def __init__(
        self,
        shape: Shape,
        layer: Layer,
        mask: Layer,
        offset=(0, 0),
        is_trigger: bool = False,
        owner=None,
    ) -> None:
        self.shape = shape
        self.layer = layer
        self.mask = mask
        self.offset = Vector2(offset)
        self.is_trigger = is_trigger
        self.owner = owner

    def center(self, position) -> Vector2:
        """Where the shape is centered when the body is at `position`."""
        return Vector2(position) + self.offset

    def bounds(self, position) -> Bounds:
        return self.shape.bounds(self.center(position))

    def can_collide(self, other: "Collider") -> bool:
        return bool(self.layer & other.mask) and bool(other.layer & self.mask)
