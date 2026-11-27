from __future__ import annotations

from pathlib import Path

import pygame

# Sheets shared between all animations/objects using the same file.
_sheet_cache: dict[Path, pygame.Surface] = {}


def _load_sheet(path: Path) -> pygame.Surface:
    sheet = _sheet_cache.get(path)
    if sheet is None:
        sheet = pygame.image.load(path)
        # convert_alpha needs a display; fall back to the raw surface without one
        if pygame.display.get_surface() is not None:
            sheet = sheet.convert_alpha()
        _sheet_cache[path] = sheet
    return sheet


class Animation:
    """A sequence of frames cut from a sprite sheet grid.

    frames: list of (row, col) cells of the sheet, played in order.
    fps: frames shown per second.
    loop: restart from the first frame when finished, else hold the last one.
    """

    def __init__(
        self,
        spritesheet: str | Path | pygame.Surface,
        rows: int,
        cols: int,
        frames: list[tuple[int, int]],
        fps: float = 4,
        loop: bool = True,
    ) -> None:
        if rows <= 0 or cols <= 0:
            raise ValueError("rows and cols must be positive")
        if not frames:
            raise ValueError("animation needs at least one frame")
        for row, col in frames:
            if not (0 <= row < rows and 0 <= col < cols):
                raise ValueError(f"frame ({row}, {col}) outside {rows}x{cols} sheet")
        if fps <= 0:
            raise ValueError("fps must be positive")

        self._spritesheet = spritesheet
        self.rows = rows
        self.cols = cols
        self.frames = frames
        self.fps = fps
        self.loop = loop
        self._surfaces: list[pygame.Surface] | None = None

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    @property
    def duration(self) -> float:
        return self.frame_count / self.fps

    def _build_surfaces(self) -> list[pygame.Surface]:
        if isinstance(self._spritesheet, pygame.Surface):
            sheet = self._spritesheet
        else:
            sheet = _load_sheet(Path(self._spritesheet).resolve())
        w = sheet.get_width() // self.cols
        h = sheet.get_height() // self.rows
        return [sheet.subsurface(pygame.Rect(col * w, row * h, w, h)) for row, col in self.frames]

    def get_frame(self, index: int) -> pygame.Surface:
        # Loaded lazily so animations can be defined before the display exists.
        if self._surfaces is None:
            self._surfaces = self._build_surfaces()
        return self._surfaces[index]

    def frame_index_at(self, time: float) -> int:
        index = int(time * self.fps)
        if self.loop:
            return index % self.frame_count
        return min(index, self.frame_count - 1)

    def is_finished(self, time: float) -> bool:
        return not self.loop and time >= self.duration
