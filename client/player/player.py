import pygame

from server.player_data import PlayerData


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

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, self.position, self.radius)