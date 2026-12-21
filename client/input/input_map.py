from typing import Any

from client.core.event_manager import EventKeys, EventMods, EventMouse
from client.input.actions import InputAction
from client.input.bindings import (
    InputBinding,
    JoyAxisBinding,
    JoyButtonBinding,
    KeyBinding,
    MouseButtonBinding,
    binding_from_dict,
)
from client.input.pad_layouts import PadAxis, PadButton

DEFAULT_BINDINGS: dict[InputAction, tuple[InputBinding, ...]] = {
    InputAction.MOVE_UP: (
        KeyBinding(EventKeys.W), KeyBinding(EventKeys.UP),
        JoyAxisBinding(PadAxis.LEFT_Y, -1), JoyButtonBinding(PadButton.DPAD_UP),
    ),
    InputAction.MOVE_DOWN: (
        KeyBinding(EventKeys.S), KeyBinding(EventKeys.DOWN),
        JoyAxisBinding(PadAxis.LEFT_Y, 1), JoyButtonBinding(PadButton.DPAD_DOWN),
    ),
    InputAction.MOVE_LEFT: (
        KeyBinding(EventKeys.A), KeyBinding(EventKeys.LEFT),
        JoyAxisBinding(PadAxis.LEFT_X, -1), JoyButtonBinding(PadButton.DPAD_LEFT),
    ),
    InputAction.MOVE_RIGHT: (
        KeyBinding(EventKeys.D), KeyBinding(EventKeys.RIGHT),
        JoyAxisBinding(PadAxis.LEFT_X, 1), JoyButtonBinding(PadButton.DPAD_RIGHT),
    ),
    # the mouse aims by position , so only the stick is bound here
    InputAction.AIM_UP: (JoyAxisBinding(PadAxis.RIGHT_Y, -1),),
    InputAction.AIM_DOWN: (JoyAxisBinding(PadAxis.RIGHT_Y, 1),),
    InputAction.AIM_LEFT: (JoyAxisBinding(PadAxis.RIGHT_X, -1),),
    InputAction.AIM_RIGHT: (JoyAxisBinding(PadAxis.RIGHT_X, 1),),
    InputAction.SHOOT: (
        MouseButtonBinding(EventMouse.LEFT),
        JoyAxisBinding(PadAxis.RIGHT_TRIGGER), JoyButtonBinding(PadButton.RIGHT_BUMPER),
    ),
    InputAction.MORPH: (KeyBinding(EventKeys.E), JoyButtonBinding(PadButton.A)),
    InputAction.TOGGLE_DEBUG: (KeyBinding(EventKeys.G, EventMods.CTRL | EventMods.SHIFT),),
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
        if old == new:
            return
        if new in bindings:
            del bindings[index]
        else:
            bindings[index] = new

    def reset_defaults(self) -> None:
        self._bindings = {action: list(DEFAULT_BINDINGS.get(action, ())) for action in InputAction}

    def to_dict(self) -> dict[str, list[dict[str, Any]]]:
        """JSON-friendly form: action name -> list of bindings."""
        return {action.name: [binding.to_dict() for binding in bindings] for action, bindings in self._bindings.items()}

    def load_dict(self, data: dict[str, Any]) -> None:
        """Replace bindings with `to_dict`'s output. Actions missing from `data` keep their defaults.

        Raises ValueError, KeyError or TypeError if `data` is invalid, and then nothing changes.
        """
        if not isinstance(data, dict):
            raise TypeError(f"input map must be an object, got {data!r}")
        loaded: dict[InputAction, list[InputBinding]] = {}
        for name, entries in data.items():
            if name not in InputAction.__members__:
                continue  # action that no longer exists
            if not isinstance(entries, list):
                raise TypeError(f"bindings of {name} must be a list, got {entries!r}")
            bindings: list[InputBinding] = []
            for entry in entries:
                binding = binding_from_dict(entry)
                if binding not in bindings:
                    bindings.append(binding)
            loaded[InputAction[name]] = bindings

        self.reset_defaults()
        self._bindings.update(loaded)
