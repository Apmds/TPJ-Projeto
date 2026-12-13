"""General debug overlay, toggled by the TOGGLE_DEBUG input action (Ctrl+Shift+G by default).

Anything can plug into it while it exists:
- a *section*: a titled list of text lines, shown in a panel on the screen;
- a *world layer*: a function that draws in world space (through the camera),
  under the panel. The game world uses one for the collider outlines.

The overlay itself always shows the frame rate. Sections and layers are called
only while the overlay is on, so they cost nothing otherwise.
"""
from __future__ import annotations

from collections.abc import Callable

import pygame

from client.input.actions import InputAction
from client.input.input_handler import InputHandler
from client.renderer import Font, Renderer

Section = Callable[[], list[str]]
WorldLayer = Callable[[Renderer], None]

PANEL_MARGIN = 10
PANEL_PADDING = 8
LINE_SPACING = 2
PANEL_COLOR = (0, 0, 0, 170)
TITLE_COLOR = (255, 220, 120)
TEXT_COLOR = (235, 235, 235)


class DebugOverlay:
    __instance: DebugOverlay | None = None

    @staticmethod
    def get_instance() -> DebugOverlay:
        if DebugOverlay.__instance is None:
            DebugOverlay()
        return DebugOverlay.__instance

    def __init__(self):
        if DebugOverlay.__instance is not None:
            raise Exception("DebugOverlay was initialized twice")
        DebugOverlay.__instance = self

        self.enabled = False
        self.sections: dict[str, Section] = {}
        self.world_layers: dict[str, WorldLayer] = {}
        self._font: Font | None = None  # made on first draw, after pygame.font.init()

    def toggle(self) -> None:
        self.enabled = not self.enabled

    def update(self) -> None:
        if InputHandler.get_instance().just_pressed(InputAction.TOGGLE_DEBUG):
            self.toggle()

    # ------------------------------------------------------------- plug-ins

    def add_section(self, name: str, section: Section) -> None:
        self.sections[name] = section

    def remove_section(self, name: str) -> None:
        self.sections.pop(name, None)

    def add_world_layer(self, name: str, layer: WorldLayer) -> None:
        self.world_layers[name] = layer

    def remove_world_layer(self, name: str) -> None:
        self.world_layers.pop(name, None)

    # ----------------------------------------------------------------- draw

    def lines(self) -> list[tuple[str, bool]]:
        """Every line of the panel, as (text, is_title)."""
        renderer = Renderer.get_instance()
        lines = [("Debug (Ctrl+Shift+G)", True), (f"FPS {renderer.fps:5.1f}   frame {renderer.dt * 1000:4.1f} ms", False)]
        for name, section in self.sections.items():
            lines.append((name, True))
            lines.extend((line, False) for line in section())
        return lines

    def draw(self) -> None:
        if not self.enabled:
            return
        renderer = Renderer.get_instance()
        for layer in self.world_layers.values():
            layer(renderer)
        self._draw_panel(renderer)

    def _draw_panel(self, renderer: Renderer) -> None:
        if self._font is None:
            self._font = Font(size=15)
        font = self._font

        lines = self.lines()
        line_height = font.size + LINE_SPACING
        width = max(font.measure(text).x for text, _ in lines) + 2 * PANEL_PADDING
        height = len(lines) * line_height + 2 * PANEL_PADDING
        left = renderer.display.width - width - PANEL_MARGIN

        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill(PANEL_COLOR)
        renderer.blit(panel, (left, PANEL_MARGIN), scale=False, ui=True)

        y = PANEL_MARGIN + PANEL_PADDING
        for text, is_title in lines:
            color = TITLE_COLOR if is_title else TEXT_COLOR
            renderer.draw_text(font, text, (left + PANEL_PADDING, y), color, ui=True)
            y += line_height
