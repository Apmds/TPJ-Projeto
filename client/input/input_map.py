import pygame

from client.input.actions import InputAction
from client.input.bindings import (
    XBOX_A,
    XBOX_DPAD,
    XBOX_LEFT_X,
    XBOX_LEFT_Y,
    XBOX_RB,
    XBOX_RIGHT_TRIGGER,
    XBOX_RIGHT_X,
    XBOX_RIGHT_Y,
    InputBinding,
    JoyAxisBinding,
    JoyButtonBinding,
    JoyHatBinding,
    KeyBinding,
    MouseButtonBinding,
)

DEFAULT_BINDINGS: dict[InputAction, tuple[InputBinding, ...]] = {
    InputAction.MOVE_UP: (
        KeyBinding(pygame.K_w), KeyBinding(pygame.K_UP),
        JoyAxisBinding(XBOX_LEFT_Y, -1), JoyHatBinding(XBOX_DPAD, 0, 1),
    ),
    InputAction.MOVE_DOWN: (
        KeyBinding(pygame.K_s), KeyBinding(pygame.K_DOWN),
        JoyAxisBinding(XBOX_LEFT_Y, 1), JoyHatBinding(XBOX_DPAD, 0, -1),
    ),
    InputAction.MOVE_LEFT: (
        KeyBinding(pygame.K_a), KeyBinding(pygame.K_LEFT),
        JoyAxisBinding(XBOX_LEFT_X, -1), JoyHatBinding(XBOX_DPAD, -1, 0),
    ),
    InputAction.MOVE_RIGHT: (
        KeyBinding(pygame.K_d), KeyBinding(pygame.K_RIGHT),
        JoyAxisBinding(XBOX_LEFT_X, 1), JoyHatBinding(XBOX_DPAD, 1, 0),
    ),
    # the mouse aims by position (see PlayerController), so only the stick is bound here
    InputAction.AIM_UP: (JoyAxisBinding(XBOX_RIGHT_Y, -1),),
    InputAction.AIM_DOWN: (JoyAxisBinding(XBOX_RIGHT_Y, 1),),
    InputAction.AIM_LEFT: (JoyAxisBinding(XBOX_RIGHT_X, -1),),
    InputAction.AIM_RIGHT: (JoyAxisBinding(XBOX_RIGHT_X, 1),),
    InputAction.SHOOT: (
        MouseButtonBinding(1),
        JoyAxisBinding(XBOX_RIGHT_TRIGGER, trigger=True), JoyButtonBinding(XBOX_RB),
    ),
    InputAction.MORPH: (KeyBinding(pygame.K_e), JoyButtonBinding(XBOX_A)),
    InputAction.TOGGLE_DEBUG: (KeyBinding(pygame.K_g, pygame.KMOD_CTRL | pygame.KMOD_SHIFT),),
}


class InputMap:
    """Which bindings trigger each action."""

    def __init__(self) -> None:
        self._bindings: dict[InputAction, list[InputBinding]] = {}
        self.reset_defaults()

    def bindings(self, action: InputAction) -> list[InputBinding]:
        return list(self._bindings[action])

    def add(self, action: InputAction, binding: InputBinding) -> None:
        if binding not in self._bindings[action]:
            self._bindings[action].append(binding)

    def remove(self, action: InputAction, binding: InputBinding) -> None:
        """Raises ValueError if the action doesn't have the binding."""
        self._bindings[action].remove(binding)

    def rebind(self, action: InputAction, old: InputBinding, new: InputBinding) -> None:
        """Replace `old` with `new`, in the same place. Raises ValueError if the action doesn't have `old`."""
        bindings = self._bindings[action]
        index = bindings.index(old)
        if new in bindings:
            del bindings[index]
        else:
            bindings[index] = new

    def reset_defaults(self) -> None:
        self._bindings = {action: list(DEFAULT_BINDINGS.get(action, ())) for action in InputAction}
