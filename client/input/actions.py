from enum import Enum, auto


class InputAction(Enum):
    """Something the player can ask for, independent of the key or button used."""

    MOVE_UP = auto()
    MOVE_DOWN = auto()
    MOVE_LEFT = auto()
    MOVE_RIGHT = auto()

    # for aiming with a stick. the mouse aims by position instead
    AIM_UP = auto()
    AIM_DOWN = auto()
    AIM_LEFT = auto()
    AIM_RIGHT = auto()

    SHOOT = auto()
    MORPH = auto()

    TOGGLE_DEBUG = auto()


# Actions that keep working while a text box has the keyboard.
ALWAYS_ACTIVE: frozenset[InputAction] = frozenset({InputAction.TOGGLE_DEBUG})
