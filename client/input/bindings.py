from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pygame

from client.event_manager import EventMods, EventMouse
from client.input.pad_layouts import TRIGGERS, PadAxis, PadButton

_MOUSE_NAMES = {EventMouse.LEFT: "Left mouse", EventMouse.MIDDLE: "Middle mouse", EventMouse.RIGHT: "Right mouse"}

# Modifier groups a KeyBinding can require. Either side counts (LCTRL or RCTRL is Ctrl).
_MODIFIERS = ((EventMods.CTRL, "Ctrl"), (EventMods.SHIFT, "Shift"), (EventMods.ALT, "Alt"))


@dataclass
class RawInputState:
    """What is physically held right now, filled by the InputHandler from events.

    `*_went_down` hold inputs that went down since the last frame.
    """

    keys_down: set[int] = field(default_factory=set)
    keys_went_down: set[int] = field(default_factory=set)
    mods: int = 0
    mouse_down: set[int] = field(default_factory=set)
    mouse_went_down: set[int] = field(default_factory=set)
    # Every pad is merged for simplicity
    joy_down: set[PadButton] = field(default_factory=set)
    joy_went_down: set[PadButton] = field(default_factory=set)
    joy_axes: dict[PadAxis, float] = field(default_factory=dict)  # -1..1, as pygame gives it
    prev_joy_axes: dict[PadAxis, float] = field(default_factory=dict)

    def end_frame(self) -> None:
        self.keys_went_down.clear()
        self.mouse_went_down.clear()
        self.joy_went_down.clear()
        self.prev_joy_axes = dict(self.joy_axes)

    def clear(self) -> None:
        """Release everything (e.g. the window lost focus)."""
        self.__init__()


class InputBinding(ABC):
    """One physical input that can trigger an action."""

    @abstractmethod
    def value(self, raw: RawInputState) -> float:
        """How much the input is pressed, 0..1."""

    @abstractmethod
    def went_down(self, raw: RawInputState) -> bool:
        """True if the input was pressed since the last frame."""

    @abstractmethod
    def label(self) -> str:
        """Name to show to the player, e.g. in a remap menu."""


@dataclass(frozen=True)
class KeyBinding(InputBinding):
    key: int
    mods: int = 0  # modifiers that must be held too (extra ones are allowed)

    def __post_init__(self) -> None:
        # keep only the modifier groups, so LCTRL becomes "either Ctrl" and num/caps lock are dropped
        groups = 0
        for group, _ in _MODIFIERS:
            if self.mods & group:
                groups |= group
        object.__setattr__(self, "mods", groups)

    def _mods_held(self, raw: RawInputState) -> bool:
        return all(raw.mods & group for group, _ in _MODIFIERS if self.mods & group)

    def value(self, raw: RawInputState) -> float:
        return 1.0 if self.key in raw.keys_down and self._mods_held(raw) else 0.0

    def went_down(self, raw: RawInputState) -> bool:
        return self.key in raw.keys_went_down and self._mods_held(raw)

    def label(self) -> str:
        key_name = " ".join(word.capitalize() for word in pygame.key.name(self.key).split())
        mod_names = [name for group, name in _MODIFIERS if self.mods & group]
        return "+".join([*mod_names, key_name or f"Key {self.key}"])


@dataclass(frozen=True)
class MouseButtonBinding(InputBinding):
    button: int  # pygame numbering: 1 = left, 2 = middle, 3 = right

    def value(self, raw: RawInputState) -> float:
        return 1.0 if self.button in raw.mouse_down else 0.0

    def went_down(self, raw: RawInputState) -> bool:
        return self.button in raw.mouse_went_down

    def label(self) -> str:
        return _MOUSE_NAMES.get(self.button, f"Mouse {self.button}")


@dataclass(frozen=True)
class JoyButtonBinding(InputBinding):
    button: PadButton

    def value(self, raw: RawInputState) -> float:
        return 1.0 if self.button in raw.joy_down else 0.0

    def went_down(self, raw: RawInputState) -> bool:
        return self.button in raw.joy_went_down

    def label(self) -> str:
        return self.button.name.replace("_", " ").capitalize().replace("Dpad", "D-pad")


@dataclass(frozen=True)
class JoyAxisBinding(InputBinding):
    """One direction of a stick (a stick half), or a whole trigger.

    Sticks rest at 0 and go -1..1, so `sign` picks the half. Triggers rest at
    -1 and go to 1, and `sign` is ignored.
    """

    axis: PadAxis
    sign: int = 1
    deadzone: float = 0.2

    @property
    def trigger(self) -> bool:
        return self.axis in TRIGGERS

    def __post_init__(self) -> None:
        if self.sign not in (-1, 1):
            raise ValueError(f"sign must be -1 or 1, got {self.sign}")
        if not 0 <= self.deadzone < 1:
            raise ValueError(f"deadzone must be in [0, 1), got {self.deadzone}")

    def _strength(self, axis_value: float) -> float:
        pushed = (axis_value + 1) / 2 if self.trigger else axis_value * self.sign
        if pushed <= self.deadzone:
            return 0.0
        return min(1.0, (pushed - self.deadzone) / (1 - self.deadzone))

    def _rest(self) -> float:
        return -1.0 if self.trigger else 0.0

    def value(self, raw: RawInputState) -> float:
        return self._strength(raw.joy_axes.get(self.axis, self._rest()))

    def went_down(self, raw: RawInputState) -> bool:
        before = self._strength(raw.prev_joy_axes.get(self.axis, self._rest()))
        return before < 0.5 <= self.value(raw)

    def label(self) -> str:
        if self.trigger:
            return self.axis.name.replace("_", " ").capitalize()  # "Left trigger"
        side, direction = self.axis.name.split("_")  # e.g. "LEFT", "X"
        directions = {("X", -1): "left", ("X", 1): "right", ("Y", -1): "up", ("Y", 1): "down"}
        return f"{side.capitalize()} stick {directions[(direction, self.sign)]}"

