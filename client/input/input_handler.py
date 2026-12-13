from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto

import pygame

from client.event_manager import Event, EventManager, EventType
from client.input.actions import ALWAYS_ACTIVE, InputAction
from client.input.bindings import JoyAxisBinding, JoyButtonBinding, JoyHatBinding, RawInputState
from client.input.input_map import InputMap

_JOY_BINDINGS = (JoyButtonBinding, JoyAxisBinding, JoyHatBinding)


class InputDevice(Enum):
    KEYBOARD_MOUSE = auto()
    GAMEPAD = auto()


@dataclass
class ActionState:
    pressed: bool = False
    just_pressed: bool = False  # pressed this frame
    just_released: bool = False
    strength: float = 0.0


class InputHandler:
    """Turns raw input evetns into the state of each InputAction.

    It watches raw events before every other handler and never consumes them,
    keeps what is held in a RawInputState, and once per frame (`update`) asks
    each action's bindings how pressed they are.
    """

    PRIORITY = 1000  # before every other handler, so it sees every event

    __instance = None

    @staticmethod
    def get_instance() -> InputHandler:
        if InputHandler.__instance is None:
            InputHandler()
        return InputHandler.__instance

    def __init__(self):
        if InputHandler.__instance is not None:
            raise Exception("InputHandler was initialized twice")
        InputHandler.__instance = self

        self.input_map = InputMap()
        self.raw = RawInputState()
        self.states = {action: ActionState() for action in InputAction}
        self.last_device = InputDevice.KEYBOARD_MOUSE
        # Open joysticks by instance id. pygame closes a joystick nobody references.
        self.joysticks: dict[int, pygame.joystick.JoystickType] = {}

        self._raw_handlers: dict[int, Callable[[Event], None]] = {
            EventType.KEYDOWN: self._on_key_down,
            EventType.KEYUP: self._on_key_up,
            EventType.MOUSEBUTTONDOWN: self._on_mouse_down,
            EventType.MOUSEBUTTONUP: self._on_mouse_up,
            EventType.MOUSEMOTION: self._on_mouse_motion,
            EventType.WINDOWFOCUSLOST: self._on_focus_lost,
            EventType.JOYBUTTONDOWN: self._on_joy_button_down,
            EventType.JOYBUTTONUP: self._on_joy_button_up,
            EventType.JOYAXISMOTION: self._on_joy_axis,
            EventType.JOYHATMOTION: self._on_joy_hat,
            EventType.JOYDEVICEADDED: self._on_joy_added,
            EventType.JOYDEVICEREMOVED: self._on_joy_removed,
        }
        event_manager = EventManager.get_instance()
        for event_type in self._raw_handlers:
            event_manager.register_handler(event_type, self.handle_event, priority=self.PRIORITY)

    # ------------------------------------------------------------- queries

    @property
    def enabled(self) -> bool:
        """False while the keyboard is not captured (by a textbox for example). only ALWAYS_ACTIVE actions work then."""
        return not EventManager.get_instance().keyboard_captured

    def is_pressed(self, action: InputAction) -> bool:
        return self.states[action].pressed

    def just_pressed(self, action: InputAction) -> bool:
        return self.states[action].just_pressed

    def just_released(self, action: InputAction) -> bool:
        return self.states[action].just_released

    def strength(self, action: InputAction) -> float:
        return self.states[action].strength

    # ------------------------------------------------------------- per frame

    def update(self) -> None:
        """Recompute every action from the raw state. Call once per frame after EventManager.handle_events()."""
        enabled = self.enabled
        for action, state in self.states.items():
            active = enabled or action in ALWAYS_ACTIVE
            bindings = self.input_map.bindings(action) if active else []
            values = [(binding, binding.value(self.raw), binding.went_down(self.raw)) for binding in bindings]

            was_pressed = state.pressed
            went_down = any(went for _, _, went in values)
            state.strength = max((value for _, value, _ in values), default=0.0)
            state.pressed = state.strength > 0 or went_down
            state.just_pressed = went_down or (state.pressed and not was_pressed)
            state.just_released = was_pressed and not state.pressed

            # A stick only counts as "using the pad" once it moves an action past its deadzone.
            if state.just_pressed and any(
                isinstance(binding, _JOY_BINDINGS) and (value > 0 or went)
                for binding, value, went in values
            ):
                self.last_device = InputDevice.GAMEPAD

        self.raw.end_frame()

    # ------------------------------------------------------------- raw events

    def handle_event(self, event: Event) -> bool:
        self._raw_handlers[event.type](event)
        return False

    def _on_key_down(self, event: Event) -> None:
        key = event.get("key")
        self.raw.keys_down.add(key)
        self.raw.keys_went_down.add(key)
        self.raw.mods = event.get("mod") or 0
        self.last_device = InputDevice.KEYBOARD_MOUSE

    def _on_key_up(self, event: Event) -> None:
        self.raw.keys_down.discard(event.get("key"))
        self.raw.mods = event.get("mod") or 0

    def _on_mouse_down(self, event: Event) -> None:
        button = event.get("button")
        self.raw.mouse_down.add(button)
        self.raw.mouse_went_down.add(button)
        self.last_device = InputDevice.KEYBOARD_MOUSE

    def _on_mouse_up(self, event: Event) -> None:
        self.raw.mouse_down.discard(event.get("button"))

    def _on_mouse_motion(self, event: Event) -> None:
        self.last_device = InputDevice.KEYBOARD_MOUSE

    def _on_focus_lost(self, event: Event) -> None:
        # inputs released outside the window never send an "up" event
        self.raw.clear()
        self._read_joysticks()

    def _on_joy_button_down(self, event: Event) -> None:
        button = event.get("button")
        self.raw.joy_down.add(button)
        self.raw.joy_went_down.add(button)
        self.last_device = InputDevice.GAMEPAD

    def _on_joy_button_up(self, event: Event) -> None:
        self.raw.joy_down.discard(event.get("button"))

    def _on_joy_axis(self, event: Event) -> None:
        # the device switch happens in update(), once an action is past its deadzone
        self.raw.joy_axes[event.get("axis")] = event.get("value")

    def _on_joy_hat(self, event: Event) -> None:
        hat = event.get("hat")
        x, y = event.get("value")
        old_x, old_y = self.raw.joy_hats.get(hat, (0, 0))
        if x and x != old_x:
            self.raw.joy_hats_went.add((hat, x, 0))
        if y and y != old_y:
            self.raw.joy_hats_went.add((hat, 0, y))
        self.raw.joy_hats[hat] = (x, y)
        if x or y:
            self.last_device = InputDevice.GAMEPAD

    def _on_joy_added(self, event: Event) -> None:
        joystick = pygame.joystick.Joystick(event.get("device_index"))
        self.joysticks[joystick.get_instance_id()] = joystick
        self._read_joysticks()

    def _on_joy_removed(self, event: Event) -> None:
        self.joysticks.pop(event.get("instance_id"), None)
        # every pad is merged into one state, so start over from the pads still plugged in
        self.raw.joy_down.clear()
        self.raw.joy_axes.clear()
        self.raw.joy_hats.clear()
        self._read_joysticks()

    def _read_joysticks(self) -> None:
        """Read where the axes and hats of the open joysticks are now, since
        motion events only come when they move (e.g. a stick already pushed
        when the pad is plugged in, or still pushed when the window gets focus back)."""
        for joystick in self.joysticks.values():
            for axis in range(joystick.get_numaxes()):
                self.raw.joy_axes[axis] = joystick.get_axis(axis)
            for hat in range(joystick.get_numhats()):
                self.raw.joy_hats[hat] = joystick.get_hat(hat)
