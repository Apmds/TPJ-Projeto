"""Plain pygame calls that don't need the Renderer, for modules the renderer
itself depends on (resource_loader)."""

from pathlib import Path

import pygame
from pygame.typing import Point

from client.renderer.constants import Color, RawFont, Surface

# What pygame raises when a file can't be decoded.
LoadError = pygame.error


def display_ready() -> bool:
    """Whether a window exists (convert_alpha needs one)."""
    return pygame.display.get_surface() is not None


def load_image(file: Path) -> Surface:
    surface = pygame.image.load(file)
    # convert_alpha needs a display; keep the raw surface without one
    if display_ready():
        surface = surface.convert_alpha()
    return surface


def new_surface(size: Point, fill: Color | None = None) -> Surface:
    surface = Surface(size)
    if fill is not None:
        surface.fill(fill)
    return surface


def load_font(file: Path | None, size: int) -> RawFont:
    """`file` None is pygame's default font."""
    return RawFont(file, size)
