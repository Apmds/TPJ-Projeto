from client.event_manager import EventKeys, EventMods, EventMouse
from client.input.actions import InputAction
from client.input.bindings import InputBinding, JoyAxisBinding, JoyButtonBinding, KeyBinding, MouseButtonBinding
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
