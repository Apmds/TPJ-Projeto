from collections.abc import Iterable

from common.util.vector import Vec2

Point = Iterable[float]


class Camera:
    """View into the world.

    `position` is the world point shown at the center of the screen.
    `zoom` scales world units to pixels (1 = 1 world unit per pixel).
    """

    def __init__(self, screen_size: Point, position: Point = (0, 0), zoom: float = 1.0,
                 min_zoom: float = 0.25, max_zoom: float = 4.0):
        self.screen_size = Vec2(screen_size)
        self.position = Vec2(position)
        self.min_zoom = min_zoom
        self.max_zoom = max_zoom
        self.__zoom = 1.0
        self.zoom = zoom

    @property
    def x(self) -> float:
        return self.position.x

    @property
    def y(self) -> float:
        return self.position.y

    @property
    def zoom(self) -> float:
        return self.__zoom

    @zoom.setter
    def zoom(self, value: float) -> None:
        self.__zoom = max(self.min_zoom, min(self.max_zoom, value))

    def move(self, offset: Point) -> None:
        self.position += Vec2(offset)

    def follow(self, target: Point, smoothing: float = 1.0) -> None:
        """Move toward `target`. smoothing=1 snaps; smaller values lag behind (call every frame)."""
        self.position += (Vec2(target) - self.position) * smoothing

    def world_to_screen(self, pos: Point) -> Vec2:
        return (Vec2(pos) - self.position) * self.zoom + self.screen_size / 2

    def screen_to_world(self, pos: Point) -> Vec2:
        """Inverse of world_to_screen. Use with the mouse position to pick things in the world."""
        return (Vec2(pos) - self.screen_size / 2) / self.zoom + self.position

    def visible_bounds(self) -> tuple[float, float, float, float]:
        """The visible world bounds as (left, top, right, bottom)."""
        top_left = self.screen_to_world((0, 0))
        size = self.screen_size / self.zoom
        left, top, width, height = int(top_left.x), int(top_left.y), int(size.x), int(size.y)
        return left, top, left + width, top + height
