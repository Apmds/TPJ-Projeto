from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pygame

# Joystick numbers of an Xbox pad, as SDL reports it on Linux.
XBOX_A = 0
XBOX_B = 1
XBOX_X = 2
XBOX_Y = 3
XBOX_LB = 4
XBOX_RB = 5
XBOX_BACK = 6
XBOX_START = 7

XBOX_LEFT_X = 0
XBOX_LEFT_Y = 1  # down is +
XBOX_LEFT_TRIGGER = 2
XBOX_RIGHT_X = 3
XBOX_RIGHT_Y = 4  # down is +
XBOX_RIGHT_TRIGGER = 5

XBOX_DPAD = 0  # hat number

_BUTTON_NAMES = {
    XBOX_A: "A", XBOX_B: "B", XBOX_X: "X", XBOX_Y: "Y",
    XBOX_LB: "LB", XBOX_RB: "RB", XBOX_BACK: "Back", XBOX_START: "Start",
}
_AXIS_NAMES = {
    (XBOX_LEFT_X, -1): "Left stick left", (XBOX_LEFT_X, 1): "Left stick right",
    (XBOX_LEFT_Y, -1): "Left stick up", (XBOX_LEFT_Y, 1): "Left stick down",
    (XBOX_RIGHT_X, -1): "Right stick left", (XBOX_RIGHT_X, 1): "Right stick right",
    (XBOX_RIGHT_Y, -1): "Right stick up", (XBOX_RIGHT_Y, 1): "Right stick down",
}
_TRIGGER_NAMES = {XBOX_LEFT_TRIGGER: "Left trigger", XBOX_RIGHT_TRIGGER: "Right trigger"}
_HAT_DIRECTIONS = {(0, 1): "up", (0, -1): "down", (-1, 0): "left", (1, 0): "right"}
_MOUSE_NAMES = {1: "Left mouse", 2: "Middle mouse", 3: "Right mouse"}

# Modifier groups a KeyBinding can require. Either side counts (LCTRL or RCTRL is Ctrl).
_MODIFIERS = ((pygame.KMOD_CTRL, "Ctrl"), (pygame.KMOD_SHIFT, "Shift"), (pygame.KMOD_ALT, "Alt"))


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
    # every joystick is merged: there is one local player
    joy_down: set[int] = field(default_factory=set)
    joy_went_down: set[int] = field(default_factory=set)
    joy_axes: dict[int, float] = field(default_factory=dict)  # -1..1, as pygame gives it
    prev_joy_axes: dict[int, float] = field(default_factory=dict)  # joy_axes at the end of last frame
    joy_hats: dict[int, tuple[int, int]] = field(default_factory=dict)  # (x, y), y = 1 is up
    joy_hats_went: set[tuple[int, int, int]] = field(default_factory=set)  # (hat, x, y) directions

    def end_frame(self) -> None:
        self.keys_went_down.clear()
        self.mouse_went_down.clear()
        self.joy_went_down.clear()
        self.joy_hats_went.clear()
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
    button: int

    def value(self, raw: RawInputState) -> float:
        return 1.0 if self.button in raw.joy_down else 0.0

    def went_down(self, raw: RawInputState) -> bool:
        return self.button in raw.joy_went_down

    def label(self) -> str:
        return _BUTTON_NAMES.get(self.button, f"Button {self.button}")


@dataclass(frozen=True)
class JoyAxisBinding(InputBinding):
    """One direction of a joystick axis (a stick half), or a whole trigger.

    Sticks rest at 0 and go -1..1, so `sign` picks the half. Triggers
    (`trigger=True`) rest at -1 and go to 1, and `sign` is ignored.
    """

    axis: int
    sign: int = 1
    deadzone: float = 0.2
    trigger: bool = False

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
            return _TRIGGER_NAMES.get(self.axis, f"Trigger {self.axis}")
        return _AXIS_NAMES.get((self.axis, self.sign), f"Axis {self.axis} {'+' if self.sign > 0 else '-'}")


@dataclass(frozen=True)
class JoyHatBinding(InputBinding):
    """One direction of a hat (the D-pad on most pads). A diagonal presses two directions."""

    hat: int
    x: int
    y: int  # 1 is up, like pygame

    def __post_init__(self) -> None:
        if (self.x, self.y) not in _HAT_DIRECTIONS:
            raise ValueError(f"hat direction must be one of {list(_HAT_DIRECTIONS)}, got {(self.x, self.y)}")

    def value(self, raw: RawInputState) -> float:
        hat_x, hat_y = raw.joy_hats.get(self.hat, (0, 0))
        held = hat_x == self.x if self.x else hat_y == self.y
        return 1.0 if held else 0.0

    def went_down(self, raw: RawInputState) -> bool:
        return (self.hat, self.x, self.y) in raw.joy_hats_went

    def label(self) -> str:
        direction = _HAT_DIRECTIONS[(self.x, self.y)]
        if self.hat == XBOX_DPAD:
            return f"D-pad {direction}"
        return f"Hat {self.hat} {direction}"
