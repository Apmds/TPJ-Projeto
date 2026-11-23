import pygame

from common.player_data import PlayerData


class Player:
    def __init__(self, x=320, y=240, r=240, g=240, b=240, name="Player"):
        self._data = PlayerData(name, x, y, r, g, b)
        self.move_dir = pygame.Vector2()
        self.base_speed = 250
        self.max_speed = 500 
        self.acceleration = 100  # Speed increase per second
        self.current_speed = self.base_speed
        self.radius = 20

    @property
    def name(self) -> str:
        return self._data.name

    @name.setter
    def name(self, name: str) -> None:
        if not isinstance(name, str):
            raise TypeError("name must be str")
        self._data.name = name

    @property
    def position(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.x, self._data.y)

    @position.setter
    def position(self, position) -> None:
        if not hasattr(position, "x") or not hasattr(position, "y"):
            raise TypeError("position must have x and y")
        self._data.x = position.x
        self._data.y = position.y

    @property
    def color(self) -> tuple[int, int, int]:
        return (self._data.r, self._data.g, self._data.b)

    @color.setter
    def color(self, color) -> None:
        if len(color) != 3:
            raise ValueError("color must contain r, g, b")
        r, g, b = color
        self._data.r = r
        self._data.g = g
        self._data.b = b

    @property
    def morphed(self) -> bool:
        return self._data.morphed

    @morphed.setter
    def morphed(self, morphed: bool) -> None:
        if not isinstance(morphed, bool):
            raise TypeError("morphed must be bool")
        self._data.morphed = morphed

    @property
    def morph_size(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.morph_width, self._data.morph_height)

    @morph_size.setter
    def morph_size(self, size) -> None:
        if size.x < 0 or size.y < 0:
            raise ValueError("morph size cannot be negative")
        self._data.morph_width = int(size.x)
        self._data.morph_height = int(size.y)

    def toggle_morph(self, prop=None) -> None:
        if self.morphed:
            self.morphed = False
            self._data.morph_width = 0
            self._data.morph_height = 0
            return

        if prop is None:
            return

        self.morph_size = prop.size
        self.morphed = True

    def draw(self, surface):
        if self.morphed:
            pygame.draw.rect(
                surface,
                (180, 180, 180),
                pygame.Rect(
                    int(self.position.x - self._data.morph_width / 2),
                    int(self.position.y - self._data.morph_height / 2),
                    self._data.morph_width,
                    self._data.morph_height,
                ),
            )
            return

        pygame.draw.circle(surface, self.color, self.position, self.radius)

    @property
    def ready(self) -> bool:
        return self._data.ready

    @ready.setter
    def ready(self, ready: bool) -> None:
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")
        self._data.ready = ready

    def update(self, dt):
        if self.move_dir:
            if self.current_speed < self.max_speed:
                self.current_speed += self.acceleration * dt
            self.position += self.move_dir.normalize() * self.current_speed * dt
        else:
            self.current_speed = self.base_speed  # Reset speed when not moving