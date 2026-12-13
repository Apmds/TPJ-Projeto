from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

from pygame import Vector2

from common.rules import can_shoot, is_frozen

from client.game_world import GameWorld
from client.player.player import Player


class Command(ABC):
    @abstractmethod
    def execute(self, world: GameWorld, player: Player) -> None:
        """Do the command for `player`, in `world`."""


@dataclass(frozen=True)
class MoveCommand(Command):
    """Walk towards `direction`.

    The move direction is stored and sent as whole numbers (-1, 0, 1 per axis),
    so it is snapped to the nearest of the 8 directions.
    """

    direction: Vector2

    def execute(self, world: GameWorld, player: Player) -> None:
        if is_frozen(world.phase, player.data):
            player.move_dir = Vector2()
        else:
            player.move_dir = snap_to_8_directions(self.direction)


def snap_to_8_directions(direction: Vector2) -> Vector2:
    if direction.length_squared() < 1e-12:
        return Vector2()
    eighth = math.pi / 4
    angle = round(math.atan2(direction.y, direction.x) / eighth) * eighth
    return Vector2(round(math.cos(angle)), round(math.sin(angle)))


@dataclass(frozen=True)
class AimCommand(Command):
    direction: Vector2 # zero keeps the current aim

    def execute(self, world: GameWorld, player: Player) -> None:
        if player.gun is not None and self.direction.length_squared() > 1e-6:
            player.gun.direction = self.direction


class ShootCommand(Command):
    def execute(self, world: GameWorld, player: Player) -> None:
        if player.gun is not None and can_shoot(world.phase, player.data):
            player.gun.shoot()


class ToggleMorphCommand(Command):
    """Turn into the nearest prop in range, or back into the player."""

    def execute(self, world: GameWorld, player: Player) -> None:
        if player.morphed:
            player.toggle_morph()
            return

        prop = world.prop_manager.find_nearest(player.position)
        if prop is not None:
            player.toggle_morph(prop)
