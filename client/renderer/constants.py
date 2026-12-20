"""Pygame types and flags re-exported, so the rest of the client does not import pygame."""

import pygame
from pygame.typing import ColorLike

Color = ColorLike
Surface = pygame.Surface
SRCALPHA = pygame.SRCALPHA
BLEND_RGB_MULT = pygame.BLEND_RGB_MULT
RawFont = pygame.font.Font
