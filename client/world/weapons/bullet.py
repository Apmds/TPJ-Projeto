from __future__ import annotations

from client.renderer.renderer import Renderer
from common.physics import materials
from common.game.bullet_data import BulletData
from common.physics.body import RigidBody
from common.physics.entities import make_bullet_body
from common.util.vector import Vec2
from client.world.player.player import Player
from client.config import BULLET_COLOR


class Bullet:
    """A bullet flying in a straight line. Its physics body is a trigger: the
    GameWorld kills it when it touches something other than its shooter, or
    when its lifetime runs out. A dead bullet is no longer drawn or simulated.

    `shooter` is the Player who shot it (None if unknown, e.g. they left).
    """

    def __init__(self, shooter: Player | None, data: BulletData, position, direction) -> None:
        self.shooter = shooter
        self.data = data
        self.body: RigidBody = make_bullet_body(position, direction, owner=self)

    @property
    def alive(self) -> bool:
        return self.data.alive

    @property
    def position(self) -> Vec2:
        return self.body.position

    def ignores(self, body: RigidBody) -> bool:
        """A bullet never hits the player who shot it, and passes through dead
        players (same rules as the server)."""
        owner = body.collider.owner
        if isinstance(owner, Player):
            return owner is self.shooter or owner.is_dead
        return False

    def draw(self) -> None:
        Renderer.get_instance().draw_circle(BULLET_COLOR, self.position, materials.BULLET_RADIUS)
