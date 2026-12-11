from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath
from typing import Self

import pygame

# Every resource path is relative to this folder, e.g. "player/gun.png".
ASSETS_DIR = Path(__file__).resolve().parent / "assets"

PLACEHOLDER_COLOR = (255, 0, 255)  # magenta, so a missing image stands out
PLACEHOLDER_SIZE = 16


class Resource(ABC):
    """A file loaded from the assets folder.

    Each kind of file is a subclass that says how to read it (`load`) and what
    to use instead when the file is missing or broken (`placeholder`). A
    placeholder has `empty` set, so code that cares can tell it apart.
    """

    def __init__(self, path: str, empty: bool = False) -> None:
        self.path = path
        self.empty = empty

    @classmethod
    @abstractmethod
    def load(cls, path: str, file: Path) -> Self:
        """Read `file` (the full path of `path`). Raises if it can't be read."""

    @classmethod
    @abstractmethod
    def placeholder(cls, path: str) -> Self:
        """Stand-in for a file that could not be loaded."""


class ImageResource(Resource):
    def __init__(self, path: str, surface: pygame.Surface, empty: bool = False) -> None:
        super().__init__(path, empty)
        self.surface = surface

    @classmethod
    def load(cls, path: str, file: Path) -> Self:
        surface = pygame.image.load(file)
        # convert_alpha needs a display; keep the raw surface without one
        if pygame.display.get_surface() is not None:
            surface = surface.convert_alpha()
        return cls(path, surface)

    @classmethod
    def placeholder(cls, path: str) -> Self:
        surface = pygame.Surface((PLACEHOLDER_SIZE, PLACEHOLDER_SIZE))
        surface.fill(PLACEHOLDER_COLOR)
        return cls(path, surface, empty=True)


class FontResource(Resource):
    """A font file. pygame fonts have a fixed size, so one is made per size
    asked for (and kept). The placeholder uses pygame's default font."""

    def __init__(self, path: str, file: Path | None, empty: bool = False) -> None:
        super().__init__(path, empty)
        self.file = file
        self._sizes: dict[int, pygame.font.Font] = {}

    @classmethod
    def load(cls, path: str, file: Path) -> Self:
        if not file.is_file():
            raise FileNotFoundError(file)
        return cls(path, file)

    @classmethod
    def placeholder(cls, path: str) -> Self:
        return cls(path, None, empty=True)

    def font(self, size: int) -> pygame.font.Font:
        font = self._sizes.get(size)
        if font is None:
            font = self._sizes[size] = pygame.font.Font(self.file, size)
        return font

class ResourceLoader:
    """Singleton cache of resources, keyed by their path inside the assets folder.

        loader = ResourceLoader.get_instance()
        gun = loader.get("player/gun.png", ImageResource).surface

    A file that can't be loaded is stored as its type's placeholder, so it is
    reported once and the game keeps running.
    """

    __instance: ResourceLoader | None = None

    @staticmethod
    def get_instance() -> ResourceLoader:
        if ResourceLoader.__instance is None:
            ResourceLoader()
        return ResourceLoader.__instance

    def __init__(self, base_path: Path = ASSETS_DIR) -> None:
        if ResourceLoader.__instance is not None:
            raise Exception("ResourceLoader was initialized twice")
        ResourceLoader.__instance = self

        self.base_path = base_path
        self._resources: dict[str, Resource] = {}

    @staticmethod
    def _key(path: str | PurePosixPath) -> str:
        # "player//gun.png" and "player/./gun.png" are the same resource
        return PurePosixPath(path).as_posix()

    def full_path(self, path: str) -> Path:
        return self.base_path / path

    def load[R: Resource](self, path: str, kind: type[R]) -> R:
        """Read `path` from disk as a `kind` resource and store it, replacing
        what was there. If it can't be read, its placeholder is stored."""
        key = self._key(path)
        try:
            resource = kind.load(key, self.full_path(key))
        except (OSError, pygame.error) as error:
            print(f"[resources] could not load {kind.__name__} '{key}': {error}")
            resource = kind.placeholder(key)
        self._resources[key] = resource
        return resource

    def unload(self, path: str) -> None:
        """Forget `path`. Does nothing if it isn't loaded."""
        self._resources.pop(self._key(path), None)

    def get[R: Resource](self, path: str, kind: type[R]) -> R:
        """The `kind` resource at `path`, loading it the first time."""
        resource = self._resources.get(self._key(path))
        if resource is None:
            return self.load(path, kind)
        if not isinstance(resource, kind):
            raise TypeError(f"'{path}' is loaded as {type(resource).__name__}, not {kind.__name__}")
        return resource

    def exists(self, path: str) -> bool:
        """Whether `path` is loaded (a placeholder counts)."""
        return self._key(path) in self._resources
