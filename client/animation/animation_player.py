from __future__ import annotations

from client.animation.animation import Animation
from client.renderer.renderer import Renderer
from client.renderer.constants import Surface


class AnimationPlayer:
    """Holds named animations and plays one at a time."""

    def __init__(self, animations: dict[str, Animation] | None = None) -> None:
        self._animations: dict[str, Animation] = {}
        self._current_name: str | None = None
        self._time = 0.0
        for name, animation in (animations or {}).items():
            self.add(name, animation)

    def add(self, name: str, animation: Animation) -> None:
        self._animations[name] = animation
        if self._current_name is None:
            self._current_name = name

    def remove(self, name: str) -> None:
        self._animations.pop(name, None)
        if self._current_name == name:
            self._current_name = next(iter(self._animations), None)
            self._time = 0.0

    def has(self, name: str) -> bool:
        return name in self._animations

    def play(self, name: str, restart: bool = False) -> None:
        """Switch to an animation. Playing the current one again keeps its progress unless restart."""
        if name not in self._animations:
            raise KeyError(f"unknown animation '{name}'")
        if name != self._current_name or restart:
            self._current_name = name
            self._time = 0.0

    @property
    def current_name(self) -> str | None:
        return self._current_name

    @property
    def current(self) -> Animation | None:
        if self._current_name is None:
            return None
        return self._animations[self._current_name]

    @property
    def finished(self) -> bool:
        animation = self.current
        return animation is not None and animation.is_finished(self._time)

    def update(self, dt: float) -> None:
        if self.current is not None:
            self._time += dt

    @property
    def frame(self) -> Surface | None:
        animation = self.current
        if animation is None:
            return None
        return animation.get_frame(animation.frame_index_at(self._time))

    def draw(self, center) -> None:
        """Draw the current frame centered on world position `center`."""
        frame = self.frame
        if frame is not None:
            Renderer.get_instance().blit_centered(frame, (int(center[0]), int(center[1])))
