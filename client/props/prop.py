import pygame

from common.prop_data import PropData


class Prop:
    """A rectangular map prop."""

    def __init__(self, x=320, y=240, width=16, height=16):
        if width <= 0 or height <= 0:
            raise ValueError("prop dimensions must be greater than zero")

        self.data = PropData(x, y, width, height)

    @property
    def pos(self) -> pygame.Vector2:
        return pygame.Vector2(self.data.x, self.data.y)

    @pos.setter
    def pos(self, position) -> None:
        self.data.x = position.x
        self.data.y = position.y

    @property
    def size(self) -> pygame.Vector2:
        return pygame.Vector2(self.data.width, self.data.height)

    @size.setter
    def size(self, size) -> None:
        if size.x <= 0 or size.y <= 0:
            raise ValueError("prop dimensions must be greater than zero")
        self.data.width = int(size.x)
        self.data.height = int(size.y)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.pos.x),
            int(self.pos.y),
            int(self.size.x),
            int(self.size.y),
        )

    @property
    def center(self) -> pygame.Vector2:
        return pygame.Vector2(self.rect.center)

    def distance_to(self, position: pygame.Vector2) -> float:
        return self.center.distance_to(position)

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (180, 180, 180), self.rect)

    def draw_at(self, surface: pygame.Surface, center: pygame.Vector2) -> None:
        rect = pygame.Rect(
            int(center.x - self.size.x / 2),
            int(center.y - self.size.y / 2),
            int(self.size.x),
            int(self.size.y),
        )
        pygame.draw.rect(surface, (180, 180, 180), rect)
