from __future__ import annotations

import pygame
from common.util.rect import Rect, RectLike
from common.util.vector import Vec2
from pygame.typing import Point

from client.renderer.camera import Camera
from client.renderer.constants import Color, Surface
from client.core.resource_loader import FontResource, ResourceLoader


class Display:
    def __init__(self, size: Point, caption: str | None = None, flags: int = 0, vsync: bool = False):
        self.__surface: Surface = pygame.display.set_mode((int(size[0]), int(size[1])), flags, vsync=int(vsync))
        if caption is not None:
            self.set_caption(caption)

    @property
    def surface(self) -> Surface:
        return self.__surface

    @property
    def size(self) -> Vec2:
        return Vec2(self.__surface.get_size())

    @property
    def width(self) -> int:
        return self.__surface.get_width()

    @property
    def height(self) -> int:
        return self.__surface.get_height()

    @property
    def rect(self) -> Rect:
        return Rect((0, 0), self.__surface.get_size())

    def set_caption(self, caption: str) -> None:
        pygame.display.set_caption(caption)

    def fill(self, color: Color) -> None:
        self.__surface.fill(color)

    def flip(self) -> None:
        pygame.display.flip()


class Font:
    """`filename` is a font file inside the assets folder."""

    def __init__(self, filename: str | None = None, size: int = 20):
        filename = filename or "font/ByteBounce.ttf"
        self.__font = ResourceLoader.get_instance().get(filename, FontResource).font(size)
        self.size = size

    def render(self, text: str | bytes | None, antialias: bool, color: Color, background: Color | None = None) -> Surface:
        return self.__font.render(text, antialias, color, background)

    def measure(self, text: str | bytes) -> Vec2:
        return Vec2(self.__font.size(text))


class Renderer:
    """Singleton wrapper around pygame drawing.

    Draw calls take world coordinates. When a camera is attached they are
    transformed into its view (translated and zoomed). With no camera (or ui=True),
    world coordinates are screen coordinates.

    Every draw call targets the display unless a `surf` is given.
    """

    __instance: Renderer | None = None

    @staticmethod
    def get_instance() -> Renderer:
        if Renderer.__instance is None:
            Renderer()
        return Renderer.__instance

    def __init__(self):
        if Renderer.__instance is not None:
            raise Exception("Renderer was initialized twice")
        Renderer.__instance = self

        self.__display: Display | None = None
        self.__camera: Camera | None = None
        self.__clock = pygame.time.Clock()
        self.__dt = 0.0

    # ------------------------------------------------------------------ setup

    def init(self) -> None:
        pygame.init()
        pygame.font.init()

    @staticmethod
    def make_color(color: Color) -> pygame.Color:
        return pygame.Color(color)

    @staticmethod
    def darken_color(color: Color, factor: float) -> pygame.Color:
        color = Renderer.make_color(color)
        hsla = color.hsla
        color.hsla = (hsla[0], hsla[1], hsla[2] * factor, hsla[3])
        return color

    # -------------------------------------------------------------- surfaces

    @staticmethod
    def flip_surface(surface: Surface, flip_x: bool, flip_y: bool) -> Surface:
        return pygame.transform.flip(surface, flip_x, flip_y)

    @staticmethod
    def rotate_surface(surface: Surface, angle: float) -> Surface:
        """`angle` in degrees, counterclockwise."""
        return pygame.transform.rotate(surface, angle)

    @staticmethod
    def scale_surface(surface: Surface, size: Point | float) -> Surface:
        """Nearest-neighbour scale to `size` (w, h), or by a factor when `size` is a number."""
        if isinstance(size, (int, float)):
            return pygame.transform.scale_by(surface, size)
        return pygame.transform.scale(surface, size)

    def quit(self) -> None:
        self.__display = None
        pygame.quit()

    def init_display(self, size: Point, caption: str | None = None, flags: int = 0, vsync: bool = False) -> Display:
        self.__display = Display(size, caption, flags, vsync)
        return self.__display

    @property
    def display(self) -> Display:
        if self.__display is None:
            raise RuntimeError("Renderer.init_display() was not called")
        return self.__display

    @property
    def screen(self) -> Surface:
        return self.display.surface

    # ------------------------------------------------------------------ frame

    def begin_frame(self, clear_color: Color | None = (0, 0, 0)) -> None:
        if clear_color is not None:
            self.display.fill(clear_color)

    def end_frame(self, fps: int = 60) -> float:
        """Flip the display and wait for the next frame. Returns dt in seconds."""
        self.display.flip()
        self.__dt = self.__clock.tick(fps) / 1000.0
        return self.__dt

    @property
    def dt(self) -> float:
        return self.__dt

    @property
    def fps(self) -> float:
        return self.__clock.get_fps()

    # ----------------------------------------------------------------- camera

    @property
    def camera(self) -> Camera | None:
        return self.__camera

    def attach_camera(self, camera: Camera | None) -> None:
        self.__camera = camera

    def detach_camera(self) -> None:
        self.__camera = None

    @property
    def zoom(self) -> float:
        return self.__camera.zoom if self.__camera is not None else 1.0

    def world_to_screen(self, pos: Point) -> Vec2:
        if self.__camera is None:
            return Vec2(pos)
        return self.__camera.world_to_screen(pos)

    def screen_to_world(self, pos: Point) -> Vec2:
        if self.__camera is None:
            return Vec2(pos)
        return self.__camera.screen_to_world(pos)

    def world_rect_to_screen(self, rect: RectLike) -> Rect:
        return self.__rect_to_screen(rect, ui=False)

    # ---------------------------------------------------------------- shapes

    def draw_rect(
        self,
        color: Color,
        pos: Point,
        size: Point,
        width: int = 0,
        border_radius: int = 0,
        ui: bool = False,
        surf: Surface | None = None,
    ) -> Rect:
        rect = self.__rect_to_screen((pos, size), ui)
        zoom = self.__zoom(ui)
        return Rect(pygame.draw.rect(
            self.__target(surf), color, rect, self.__scale_width(width, zoom), self.__scale_width(border_radius, zoom)
        ))

    def draw_circle(
        self,
        color: Color,
        center: Point,
        radius: float,
        width: int = 0,
        ui: bool = False,
        surf: Surface | None = None,
    ) -> Rect:
        zoom = self.__zoom(ui)
        return Rect(pygame.draw.circle(
            self.__target(surf), color, self.__to_screen(center, ui), radius * zoom, self.__scale_width(width, zoom)
        ))

    def draw_line(
        self,
        color: Color,
        start: Point,
        end: Point,
        width: int = 1,
        ui: bool = False,
        surf: Surface | None = None,
    ) -> Rect:
        zoom = self.__zoom(ui)
        return Rect(pygame.draw.line(
            self.__target(surf), color, self.__to_screen(start, ui), self.__to_screen(end, ui),
            self.__scale_width(width, zoom),
        ))

    # --------------------------------------------------------------- sprites

    def blit(
        self, image: Surface, pos: Point, scale: bool = True, ui: bool = False, surf: Surface | None = None
    ) -> Rect | None:
        """Draw `image` with its top-left at `pos`. Off-screen images are skipped (returns None)."""
        if scale:
            image = self.__zoomed(image, self.__zoom(ui))
        screen_pos = self.__to_screen(pos, ui)
        rect = Rect((round(screen_pos.x), round(screen_pos.y)), image.get_size())
        return self.__blit(image, rect, surf)

    def blit_centered(
        self, image: Surface, center: Point, scale: bool = True, ui: bool = False, surf: Surface | None = None
    ) -> Rect | None:
        """Draw `image` centered on `center`. Off-screen images are skipped (returns None)."""
        if scale:
            image = self.__zoomed(image, self.__zoom(ui))
        screen_pos = self.__to_screen(center, ui)
        rect = Rect((0, 0), image.get_size())
        rect.center = (round(screen_pos.x), round(screen_pos.y))
        return self.__blit(image, rect, surf)

    # ------------------------------------------------------------------ text

    def draw_text(
        self,
        font: Font,
        text: str,
        pos: Point,
        color: Color = (255, 255, 255),
        centered: bool = False,
        antialias: bool = True,
        background: Color | None = None,
        scale: bool = False,
        ui: bool = False,
        surf: Surface | None = None,
    ) -> Rect | None:
        """Draw text at `pos` (top-left, or center if `centered`).

        Text keeps its pixel size when zooming unless `scale` is True.
        """
        image = font.render(text, antialias, color, background)
        if centered:
            return self.blit_centered(image, pos, scale, ui, surf)
        return self.blit(image, pos, scale, ui, surf)

    # --------------------------------------------------------------- helpers

    def __target(self, surf: Surface | None) -> Surface:
        return surf if surf is not None else self.screen

    def __blit(self, image: Surface, rect: Rect, surf: Surface | None) -> Rect | None:
        target = self.__target(surf)
        if not rect.colliderect((0, 0), target.get_size()):
            return None
        return Rect(target.blit(image, rect))

    def __zoom(self, ui: bool) -> float:
        return 1.0 if ui else self.zoom

    def __to_screen(self, pos: Point, ui: bool) -> Vec2:
        return Vec2(pos) if ui else self.world_to_screen(pos)

    def __rect_to_screen(self, rect: RectLike, ui: bool) -> Rect:
        rect = Rect(rect)
        top_left = self.__to_screen(rect.topleft, ui)
        zoom = self.__zoom(ui)
        return Rect(round(top_left.x), round(top_left.y), round(rect.w * zoom), round(rect.h * zoom))

    @staticmethod
    def __scale_width(width: int, zoom: float) -> int:
        if width <= 0:
            return width
        return max(1, round(width * zoom))

    @staticmethod
    def __zoomed(image: Surface, zoom: float) -> Surface:
        if zoom == 1:
            return image
        # Nearest-neighbour keeps pixel art crisp.
        return Renderer.scale_surface(image, zoom)
