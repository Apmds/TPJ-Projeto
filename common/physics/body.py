from enum import Enum, auto

from pygame import Vector2

from common.physics.collider import Collider
from common.physics.shapes import Bounds


class BodyKind(Enum):
    STATIC = auto()     # never moves (the map)
    DYNAMIC = auto()    # moved by forces and pushed by contacts (players, props)
    KINEMATIC = auto()  # moved by code; pushes others but is never pushed back


class RigidBody:
    """A physics object: where it is, how it moves and how hard it is to push.

    The body is the source of truth for position and velocity. Game data
    (PlayerData, PropData) is synced from it after each physics step.
    """

    def __init__(
        self,
        collider: Collider,
        position=(0, 0),
        kind: BodyKind = BodyKind.DYNAMIC,
        mass: float = 1.0,
        restitution: float = 0.0,
        linear_drag: float = 0.0,
        velocity=(0, 0),
        entity_id: int | None = None,
    ) -> None:
        self.collider = collider
        self.position = position
        self.velocity = velocity
        self.force = Vector2()
        self.kind = kind
        self.mass = mass
        self.restitution = restitution
        self.linear_drag = linear_drag
        self.entity_id = entity_id
        # A frozen body cannot be pushed (e.g. the seeker during pregame).
        self.frozen = False

    # ---------------------------------------------------------------- vectors

    @property
    def position(self) -> Vector2:
        return self._position

    @position.setter
    def position(self, position) -> None:
        self._position = Vector2(position)

    @property
    def velocity(self) -> Vector2:
        return self._velocity

    @velocity.setter
    def velocity(self, velocity) -> None:
        self._velocity = Vector2(velocity)

    def bounds(self) -> Bounds:
        return self.collider.bounds(self._position)

    # ----------------------------------------------------------------- forces

    def apply_force(self, force) -> None:
        """Add a force for the next step. Forces are cleared after every step."""
        self.force += Vector2(force)

    def clear_forces(self) -> None:
        self.force = Vector2()

    # --------------------------------------------------------------- material

    @property
    def mass(self) -> float:
        return self._mass

    @mass.setter
    def mass(self, mass: float) -> None:
        if mass <= 0:
            raise ValueError("mass must be positive")
        self._mass = mass

    @property
    def inv_mass(self) -> float:
        """1 / mass, or 0 for bodies that contacts cannot push."""
        if self.kind is not BodyKind.DYNAMIC or self.frozen:
            return 0.0
        return 1.0 / self._mass

    @property
    def restitution(self) -> float:
        return self._restitution

    @restitution.setter
    def restitution(self, restitution: float) -> None:
        if not 0 <= restitution <= 1:
            raise ValueError("restitution must be between 0 and 1")
        self._restitution = restitution

    @property
    def linear_drag(self) -> float:
        return self._linear_drag

    @linear_drag.setter
    def linear_drag(self, linear_drag: float) -> None:
        if linear_drag < 0:
            raise ValueError("linear drag cannot be negative")
        self._linear_drag = linear_drag
