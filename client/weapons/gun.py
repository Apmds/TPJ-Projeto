from __future__ import annotations

import math
from pathlib import Path

import pygame
from pygame import Vector2

from client.event_manager import Event, EventManager, EventType
from client.renderer import Renderer
from common.physics.materials import MUZZLE_DISTANCE
from client.player.player import Player

GUN_IMAGE_PATH = Path(__file__).resolve().parent.parent / "assets" / "player" / "gun.png"
ORBIT_RADIUS = 9  # distance from the player's center to the gun's center

_gun_image: pygame.Surface | None = None


def _load_gun_image() -> pygame.Surface:
    """The gun sprite, pointing right (+x) with the grip below, cropped to its
    visible pixels so it is centered on the gun's position. Loaded once."""
    global _gun_image
    if _gun_image is None:
        image = pygame.image.load(GUN_IMAGE_PATH)
        _gun_image = image.subsurface(image.get_bounding_rect()).copy()
    return _gun_image


class Gun:
    """A gun held by a player. It orbits the player at ORBIT_RADIUS, pointing
    along `direction` (set with `aim_at`). Shooting posts a GUN_SHOT event; the
    GameWorld spawns the bullet.

    The direction is stored in the owner's PlayerData as `aim_angle`, so it is
    sent to the server with the local player's input and set on remote players
    from the world state.
    """

    def __init__(self, owner: Player) -> None:
        self.owner: Player = owner
        self.image = _load_gun_image()
        self.shot_seq = 0  # number of the last shot (16 bit, wraps), see BulletData

    @property
    def direction(self) -> Vector2:
        """Unit vector the gun points along."""
        angle = self.owner.data.aim_angle
        return Vector2(math.cos(angle), math.sin(angle))

    @direction.setter
    def direction(self, direction) -> None:
        direction = Vector2(direction)
        self.owner.data.aim_angle = math.atan2(direction.y, direction.x)

    @property
    def usable(self) -> bool:
        """A dead or morphed player has no gun out."""
        return not self.owner.is_dead and not self.owner.morphed

    def aim_at(self, target) -> None:
        """Point the gun from the owner toward the world point `target`."""
        offset = Vector2(target) - self.owner.position
        if offset.length_squared() > 1e-6:
            self.direction = offset.normalize()

    @property
    def angle(self) -> float:
        """Direction in degrees, counterclockwise from +x (y points down on screen)."""
        return math.degrees(math.atan2(-self.direction.y, self.direction.x))

    @property
    def position(self) -> Vector2:
        return self.owner.position + self.direction * ORBIT_RADIUS

    @property
    def muzzle(self) -> Vector2:
        """Where bullets come out: the tip of the barrel."""
        return self.owner.position + self.direction * MUZZLE_DISTANCE

    def shoot(self) -> bool:
        """Fire along the current direction. Returns False if the gun can't be used."""
        if not self.usable:
            return False
        self.shot_seq = (self.shot_seq + 1) & 0xFFFF
        EventManager.get_instance().post(Event(EventType.GUN_SHOT, {
            "shooter": self.owner.name,
            "shot_seq": self.shot_seq,
            "position": self.muzzle,
            "direction": Vector2(self.direction),
        }))
        return True

    def draw(self) -> None:
        if not self.usable:
            return
        image = self.image
        if self.direction.x < 0:
            # aiming left: flip so the grip stays below the barrel
            image = pygame.transform.flip(image, False, True)
        image = pygame.transform.rotate(image, self.angle)
        Renderer.get_instance().blit_centered(image, self.position)
