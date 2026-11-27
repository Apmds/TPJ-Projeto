from pathlib import Path

import pygame

from common.prop_data import PropData
from common.prop_types import PropType, PropTypeId
from client.animation.animation_player import AnimationPlayer
from client.animation.animation import Animation
from common.prop_types import PropTypeId

PROPS_DIR = Path(__file__).resolve().parent.parent / "assets" / "props"


def _still(file: str, rows: int = 1, cols: int = 1, cell: tuple[int, int] = (0, 0)) -> dict[str, Animation]:
    """Single-frame "idle" animation from one cell of an image."""
    return {"idle": Animation(PROPS_DIR / file, rows, cols, [cell])}

# Animations per prop type. Animation objects hold no playback state, so all
# props of a type share them; each prop gets its own AnimationPlayer.
PROP_ANIMATIONS: dict[PropTypeId, dict[str, Animation]] = {
    PropTypeId.BIG_TABLE: _still("big_table.png"),
    PropTypeId.SMALL_TABLE: _still("small_table.png"),
    PropTypeId.CHAIR: _still("chair.png", rows=1, cols=4),  # 4 facings; first one used
    PropTypeId.SHELF: _still("shelf.png"),
    PropTypeId.CHEST: _still("chest.png", rows=4, cols=5),  # open/close sheet; closed frame used
    PropTypeId.BLUE_BED: _still("blue_bed.png", cols=2),
    PropTypeId.GREEN_BED: _still("green_bed.png", cols=2),
    PropTypeId.RED_BED: _still("red_bed.png", cols=2),
    PropTypeId.BLUE_LAMP: _still("blue_lamp.png"),
    PropTypeId.GREEN_LAMP: _still("green_lamp.png"),
    PropTypeId.RED_LAMP: _still("red_lamp.png"),
    PropTypeId.BLUE_FLOWER_POT: _still("blue_flower_pot.png"),
    PropTypeId.SUNFLOWER_POT: _still("sunflower_pot.png"),
    PropTypeId.SMALL_PLANT_POT: _still("small_plant_pot.png"),
}


def make_prop_animation_player(type_id: PropTypeId) -> AnimationPlayer:
    animation_player = AnimationPlayer(PROP_ANIMATIONS[type_id])
    animation_player.play("idle")
    return animation_player


class Prop:
    """A prop on the map: its data plus the sprite that draws it."""

    def __init__(self, data: PropData):
        self.data = data
        self.animation_player = make_prop_animation_player(data.type_id)

    @property
    def type_id(self) -> PropTypeId:
        return self.data.type_id

    @property
    def type(self) -> PropType:
        return self.data.type

    @property
    def pos(self) -> pygame.Vector2:
        """Center of the prop."""
        return pygame.Vector2(self.data.x, self.data.y)

    @pos.setter
    def pos(self, position) -> None:
        self.data.x = position.x
        self.data.y = position.y

    @property
    def size(self) -> pygame.Vector2:
        return pygame.Vector2(self.type.size)

    @property
    def rect(self) -> pygame.Rect:
        rect = pygame.Rect((0, 0), self.type.size)
        rect.center = (int(self.data.x), int(self.data.y))
        return rect

    def distance_to(self, position: pygame.Vector2) -> float:
        return self.pos.distance_to(position)

    def update(self, dt: float) -> None:
        self.animation_player.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.animation_player.draw(surface, self.pos)
