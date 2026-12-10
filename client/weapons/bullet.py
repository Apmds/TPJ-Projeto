from __future__ import annotations

from pygame import Vector2

from client.renderer import Renderer
from common.physics import materials
from common.physics.body import RigidBody
from common.physics.entities import make_bullet_body
from client.player.player import Player

BULLET_COLOR = (255, 230, 120)


class Bullet:
    """A bullet flying in a straight line. Its physics body is a trigger: the
    GameWorld kills it when it touches something other than its shooter, or
    when its lifetime runs out."""

    def __init__(self, shooter: Player | None, position, direction) -> None:
        self.shooter = shooter
        self.body: RigidBody = make_bullet_body(position, direction, owner=self)
        self.lifetime = materials.BULLET_LIFETIME
        self.alive = True

    @property
    def position(self) -> Vector2:
        return self.body.position

    def ignores(self, body: RigidBody) -> bool:
        """A bullet never hits the player who shot it."""
        return self.shooter is not None and body is self.shooter.body

    def step(self, dt: float) -> None:
        """Called every physics step: age the bullet."""
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.alive = False

    def draw(self) -> None:
        Renderer.get_instance().draw_circle(BULLET_COLOR, self.position, materials.BULLET_RADIUS)
