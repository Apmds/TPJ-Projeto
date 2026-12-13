"""Button and axis numbers of common pads, as pygame.joystick
reports them because each pad numbers its buttons differently.

This file has the numbers of the pads listed in the pygame docs and translates
them to one set of names: PadButton and PadAxis, named after an Xbox pad.
"""
from dataclasses import dataclass
from enum import Enum, auto


class PadButton(Enum):
    A = auto()
    B = auto()
    X = auto()
    Y = auto()
    LEFT_BUMPER = auto()
    RIGHT_BUMPER = auto()
    BACK = auto()  # PlayStation Share, Nintendo -
    START = auto()  # PlayStation Options, Nintendo +
    GUIDE = auto()  # Xbox, PlayStation or Home button
    LEFT_STICK = auto()  # pressing the stick in
    RIGHT_STICK = auto()
    DPAD_UP = auto()
    DPAD_DOWN = auto()
    DPAD_LEFT = auto()
    DPAD_RIGHT = auto()


class PadAxis(Enum):
    LEFT_X = auto()  # -1 left, 1 right
    LEFT_Y = auto()  # -1 up, 1 down
    RIGHT_X = auto()
    RIGHT_Y = auto()
    LEFT_TRIGGER = auto()  # -1 released, 1 fully pressed
    RIGHT_TRIGGER = auto()


# Triggers rest at -1, sticks at 0.
TRIGGERS = frozenset({PadAxis.LEFT_TRIGGER, PadAxis.RIGHT_TRIGGER})


@dataclass(frozen=True, eq=False)
class PadLayout:
    name: str
    buttons: dict[int, PadButton]  # pygame button number -> button
    axes: dict[int, PadAxis]  # pygame axis number -> axis
    dpad_hat: int | None = None  # hat number of the D-pad, on pads that report it as a hat

    def button(self, number: int) -> PadButton | None:
        """The button with this pygame number, or None if the layout doesn't know it."""
        return self.buttons.get(number)

    def axis(self, number: int) -> PadAxis | None:
        """The axis with this pygame number, or None if the layout doesn't know it."""
        return self.axes.get(number)

    def hat_buttons(self, hat: int, value: tuple[int, int]) -> set[PadButton]:
        """D-pad buttons held for a hat position (x, y), y = 1 is up. A diagonal holds two."""
        if hat != self.dpad_hat:
            return set()
        x, y = value
        held = set()
        if x < 0:
            held.add(PadButton.DPAD_LEFT)
        elif x > 0:
            held.add(PadButton.DPAD_RIGHT)
        if y > 0:
            held.add(PadButton.DPAD_UP)
        elif y < 0:
            held.add(PadButton.DPAD_DOWN)
        return held


XBOX_360 = PadLayout(
    "Xbox 360 Controller",
    buttons={
        0: PadButton.A, 1: PadButton.B, 2: PadButton.X, 3: PadButton.Y,
        4: PadButton.LEFT_BUMPER, 5: PadButton.RIGHT_BUMPER,
        6: PadButton.BACK, 7: PadButton.START,
        8: PadButton.LEFT_STICK, 9: PadButton.RIGHT_STICK,
        10: PadButton.GUIDE,
    },
    axes={
        0: PadAxis.LEFT_X, 1: PadAxis.LEFT_Y,
        2: PadAxis.LEFT_TRIGGER,
        3: PadAxis.RIGHT_X, 4: PadAxis.RIGHT_Y,
        5: PadAxis.RIGHT_TRIGGER,
    },
    dpad_hat=0,
)

PS4 = PadLayout(
    "PS4 Controller",
    buttons={
        0: PadButton.A,  # Cross
        1: PadButton.B,  # Circle
        2: PadButton.X,  # Square
        3: PadButton.Y,  # Triangle
        4: PadButton.BACK,  # Share
        5: PadButton.GUIDE,  # PS
        6: PadButton.START,  # Options
        7: PadButton.LEFT_STICK, 8: PadButton.RIGHT_STICK,
        9: PadButton.LEFT_BUMPER, 10: PadButton.RIGHT_BUMPER,
        11: PadButton.DPAD_UP, 12: PadButton.DPAD_DOWN,
        13: PadButton.DPAD_LEFT, 14: PadButton.DPAD_RIGHT,
        # 15: touch pad click, no Xbox equivalent
    },
    axes={
        0: PadAxis.LEFT_X, 1: PadAxis.LEFT_Y,
        2: PadAxis.RIGHT_X, 3: PadAxis.RIGHT_Y,
        4: PadAxis.LEFT_TRIGGER, 5: PadAxis.RIGHT_TRIGGER,
    },
)

SWITCH_PRO = PadLayout(
    "Nintendo Switch Pro Controller",
    buttons={
        0: PadButton.A, 1: PadButton.B, 2: PadButton.X, 3: PadButton.Y,
        4: PadButton.BACK,  # -
        5: PadButton.GUIDE,  # Home
        6: PadButton.START,  # +
        7: PadButton.LEFT_STICK, 8: PadButton.RIGHT_STICK,
        9: PadButton.LEFT_BUMPER, 10: PadButton.RIGHT_BUMPER,
        11: PadButton.DPAD_UP, 12: PadButton.DPAD_DOWN,
        13: PadButton.DPAD_LEFT, 14: PadButton.DPAD_RIGHT,
        # 15: capture, no Xbox equivalent
    },
    axes={
        0: PadAxis.LEFT_X, 1: PadAxis.LEFT_Y,
        2: PadAxis.RIGHT_X, 3: PadAxis.RIGHT_Y,
        4: PadAxis.LEFT_TRIGGER, 5: PadAxis.RIGHT_TRIGGER,
    },
)

LAYOUTS = (XBOX_360, PS4, SWITCH_PRO)
DEFAULT_LAYOUT = XBOX_360  # most other pads (Xbox One/Series, generic ones) use the Xbox numbers


def layout_for(joystick_name: str) -> PadLayout:
    """The layout for a pad, from `Joystick.get_name()`."""
    for layout in LAYOUTS:
        if layout.name.lower() == joystick_name.lower():
            return layout
    return DEFAULT_LAYOUT
