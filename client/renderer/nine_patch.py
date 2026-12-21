from __future__ import annotations

from common.util.rect import Rect, RectLike
from pygame.typing import Point

from client.renderer.constants import BLEND_RGB_MULT, SRCALPHA, Color, Surface
from client.renderer.renderer import Renderer
from client.core.resource_loader import ImageResource, ResourceLoader

# (left, top, right, bottom), in pixels of the source image
Margins = tuple[int, int, int, int]

# Rendered sizes kept per patch. Widgets rarely change size, so this stays small.
CACHE_LIMIT = 32

class NinePatch:
    """An image cut into 9 pieces by its margins, so it can be drawn at any size.
    margins are the widths of the borders, in source pixels.
    padding is the inset of the content area. Defaults to the margins.
    """

    def __init__(
        self,
        image: str | Surface,
        margins: Margins,
        source: RectLike | None = None,
        padding: Margins | None = None,
    ) -> None:
        if isinstance(image, str):
            resource = ResourceLoader.get_instance().get(image, ImageResource)
            surface = resource.surface
            if resource.empty:
                margins = (0, 0, 0, 0)
        else:
            surface = image
        if source is not None:
            surface = surface.subsurface(Rect(source))

        width, height = surface.get_size()
        left, top, right, bottom = margins
        if min(margins) < 0 or left + right > width or top + bottom > height:
            raise ValueError(f"margins {margins} don't fit a {width}x{height} image")

        self.surface = surface
        self.margins: Margins = tuple(margins)
        self.padding: Margins = tuple(padding) if padding is not None else self.margins
        self._cache: dict[tuple[int, int], Surface] = {}

        # pieces[row][col]; None where a border is 0 wide or the center is empty
        xs = (0, left, width - right, width)
        ys = (0, top, height - bottom, height)
        self._pieces: list[list[Surface | None]] = [
            [
                surface.subsurface(xs[c], ys[r], xs[c + 1] - xs[c], ys[r + 1] - ys[r])
                if xs[c + 1] > xs[c] and ys[r + 1] > ys[r]
                else None
                for c in range(3)
            ]
            for r in range(3)
        ]

    @property
    def min_size(self) -> tuple[int, int]:
        """Smallest size drawn without shrinking the corners."""
        left, top, right, bottom = self.margins
        return left + right, top + bottom

    def render(self, size: Point) -> Surface:
        """The patch drawn at `size` (cached, don't modify the result).

        When `size` is smaller than the borders, the borders shrink to fit.
        """
        width, height = max(0, round(size[0])), max(0, round(size[1]))
        key = (width, height)
        image = self._cache.get(key)
        if image is None:
            if len(self._cache) >= CACHE_LIMIT:
                self._cache.pop(next(iter(self._cache)))
            image = self._cache[key] = self._build(width, height)
        return image

    def draw(self, pos: Point, size: Point, ui: bool = False, surf: Surface | None = None) -> Rect | None:
        """Draw stretched to `size` with the top-left at `pos`.

        Like `Renderer.blit`, the whole patch (borders included) zooms with the camera.
        Off-screen patches are skipped (returns None).
        """
        return Renderer.get_instance().blit(self.render(size), pos, scale=True, ui=ui, surf=surf)

    def content_rect(self, rect: RectLike) -> Rect:
        """The part of `rect` inside the padding, where content goes."""
        rect = Rect(rect)
        left, top, right, bottom = self.padding
        return Rect(
            rect.x + left, rect.y + top, max(0, rect.w - left - right), max(0, rect.h - top - bottom)
        )

    def tinted(self, color: Color) -> NinePatch:
        """A copy with every pixel multiplied by `color` (alpha kept)."""
        surface = self.surface.copy()
        surface.fill(color, special_flags=BLEND_RGB_MULT)
        return NinePatch(surface, self.margins, padding=self.padding)

    # --------------------------------------------------------------- helpers

    def _build(self, width: int, height: int) -> Surface:
        image = Surface((width, height), SRCALPHA)
        if Renderer.get_instance().screen is not None:
            image = image.convert_alpha()

        left, top, right, bottom = self.margins
        left, right = self._fit(left, right, width)
        top, bottom = self._fit(top, bottom, height)
        xs = (0, left, width - right, width)
        ys = (0, top, height - bottom, height)

        for r in range(3):
            for c in range(3):
                piece = self._pieces[r][c]
                dest = Rect(xs[c], ys[r], xs[c + 1] - xs[c], ys[r + 1] - ys[r])
                if piece is None or dest.w <= 0 or dest.h <= 0:
                    continue
                if piece.get_size() == dest.size:
                    image.blit(piece, dest)
                else:
                    # nearest-neighbour keeps pixel art crisp
                    image.blit(Renderer.scale_surface(piece, dest.size), dest)
        return image

    @staticmethod
    def _fit(start: int, end: int, length: int) -> tuple[int, int]:
        """Border widths that fit in `length`, shrunk proportionally if needed."""
        if start + end <= length:
            return start, end
        start = round(length * start / (start + end))
        return start, length - start
