import pygame

from common.prop_data import PropData
from common.prop_types import PropType, PropTypeId


class Prop:
    """A prop on the map."""

    def __init__(self, data: PropData):
        self.data = data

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
        pass

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (180, 180, 180), self.rect)
