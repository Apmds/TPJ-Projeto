from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto

import pygame

from client.core.event_manager import Event, EventKeys, EventManager, EventType
from client.input.actions import ALWAYS_ACTIVE, InputAction
from client.input.bindings import (
    InputBinding,
    JoyAxisBinding,
    JoyButtonBinding,
    KeyBinding,
    MouseButtonBinding,
    RawInputState,
)
from client.input.input_map import InputMap
from client.input.pad_layouts import DEFAULT_LAYOUT, TRIGGERS, PadLayout, layout_for

_JOY_BINDINGS = (JoyButtonBinding, JoyAxisBinding)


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
        # How to translate each joystick's numbers, by instance id.
        self.layouts: dict[int, PadLayout] = {}
        # Last position of each (instance id, hat), to know which D-pad buttons it released.
        self._hats: dict[tuple[int, int], tuple[int, int]] = {}
        # Set by listen_for_binding: gets the next input as a binding (None if cancelled).
        self._listener: Callable[[InputBinding | None], None] | None = None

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

    def mouse_position(self) -> tuple[int, int]:
        """Current mouse position in window coordinates."""
        return pygame.mouse.get_pos()

    def is_mouse_button_pressed(self, button: int) -> bool:
        """Whether a mouse button is currently held."""
        return button in self.raw.mouse_down

    # ------------------------------------------------------------- remapping

    @property
    def listening(self) -> bool:
        return self._listener is not None

    def listen_for_binding(self, callback: Callable[[InputBinding | None], None]) -> None:
        """Turn the next input the player gives into a binding and pass it to `callback`.

        Escape cancels (`callback(None)`). The input used is consumed: it
        doesn't trigger any action or reach other handlers. Typical use in a
        remap menu: `listen_for_binding(lambda new: new and input_map.rebind(action, old, new))`.
        """
        self._listener = callback

    def cancel_listening(self) -> None:
        """Stop listening without calling the callback."""
        self._listener = None

    def _listen(self, event: Event) -> bool:
        """Give the event to the listener if it is a binding (or Escape). True if it was used."""
        escape = event.type == EventType.KEYDOWN and event.get("key") == EventKeys.ESCAPE
        binding = None if escape else self._binding_from(event)
        if binding is None and not escape:
            return False  # not a binding: handle it normally, keep listening
        callback, self._listener = self._listener, None  # cleared first, so the callback can listen again
        callback(binding)
        return True

    def _binding_from(self, event: Event) -> InputBinding | None:
        """The binding an event would make, or None if it doesn't make one."""
        match event.type:
            case EventType.KEYDOWN:
                return self._key_binding(event)
            case EventType.MOUSEBUTTONDOWN:
                return MouseButtonBinding(event.get("button"))
            case EventType.JOYBUTTONDOWN:
                return self._pad_button_binding(event)
            case EventType.JOYHATMOTION:
                return self._dpad_binding(event)
            case EventType.JOYAXISMOTION:
                return self._pad_axis_binding(event)
            case _:
                return None  # releases, mouse motion...

    def _key_binding(self, event: Event) -> KeyBinding | None:
        if event.get("key") in EventKeys.MODIFIERS:
            return None  # Ctrl/Shift/Alt alone: wait for the key pressed with them
        return KeyBinding(event.get("key"), event.get("mod") or 0)

    def _pad_button_binding(self, event: Event) -> JoyButtonBinding | None:
        button = self._layout(event).button(event.get("button"))
        if button is None:
            return None  # a button this pad's layout doesn't know
        return JoyButtonBinding(button)

    def _dpad_binding(self, event: Event) -> JoyButtonBinding | None:
        held = self._layout(event).hat_buttons(event.get("hat"), event.get("value"))
        if len(held) != 1:
            return None  # back in the middle, or a diagonal (which direction was meant?)
        return JoyButtonBinding(held.pop())

    def _pad_axis_binding(self, event: Event) -> JoyAxisBinding | None:
        axis = self._layout(event).axis(event.get("axis"))
        if axis is None:
            return None  # an axis this pad's layout doesn't know
        value = event.get("value")

        if axis in TRIGGERS:
            pulled = (value + 1) / 2  # triggers go -1 (released) .. 1 (fully pressed)
            if pulled <= 0.5:
                return None  # not pulled far enough yet
            return JoyAxisBinding(axis)

        if abs(value) <= 0.5:
            return None  # stick not pushed far enough yet
        direction = 1 if value > 0 else -1
        return JoyAxisBinding(axis, direction)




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
        if self.listening and self._listen(event):
            return True  # when remapping, nothing else gets it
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

    # Pad events carry the pad's own numbers; its PadLayout turns them into
    # PadButton / PadAxis names. Numbers the layout doesn't know are ignored.

    def _layout(self, event: Event) -> PadLayout:
        return self.layouts.get(event.get("instance_id"), DEFAULT_LAYOUT)

    def _on_joy_button_down(self, event: Event) -> None:
        button = self._layout(event).button(event.get("button"))
        if button is None:
            return
        self.raw.joy_down.add(button)
        self.raw.joy_went_down.add(button)
        self.last_device = InputDevice.GAMEPAD

    def _on_joy_button_up(self, event: Event) -> None:
        button = self._layout(event).button(event.get("button"))
        self.raw.joy_down.discard(button)

    def _on_joy_axis(self, event: Event) -> None:
        # the device switch happens in update(), once an action is past its deadzone
        axis = self._layout(event).axis(event.get("axis"))
        if axis is not None:
            self.raw.joy_axes[axis] = event.get("value")

    def _on_joy_hat(self, event: Event) -> None:
        # pads like the Xbox one report the D-pad as a hat: turn it into D-pad buttons
        layout = self._layout(event)
        key = (event.get("instance_id"), event.get("hat"))
        held_before = layout.hat_buttons(key[1], self._hats.get(key, (0, 0)))
        held_now = layout.hat_buttons(key[1], event.get("value"))
        self._hats[key] = event.get("value")
        self.raw.joy_down -= held_before - held_now
        self.raw.joy_down |= held_now
        self.raw.joy_went_down |= held_now - held_before
        if held_now:
            self.last_device = InputDevice.GAMEPAD

    def _on_joy_added(self, event: Event) -> None:
        joystick = pygame.joystick.Joystick(event.get("device_index"))
        instance_id = joystick.get_instance_id()
        self.joysticks[instance_id] = joystick
        self.layouts[instance_id] = layout_for(joystick.get_name())
        self._read_joysticks()

    def _on_joy_removed(self, event: Event) -> None:
        instance_id = event.get("instance_id")
        self.joysticks.pop(instance_id, None)
        self.layouts.pop(instance_id, None)
        # every pad is merged into one state, so start over from the pads still plugged in
        self.raw.joy_down.clear()
        self.raw.joy_axes.clear()
        self._read_joysticks()

    def _read_joysticks(self) -> None:
        """Read what the open joysticks hold now, since events only come when
        something changes (e.g. a stick already pushed when the pad is plugged
        in, or still pushed when the window gets focus back)."""
        self._hats.clear()
        for instance_id, joystick in self.joysticks.items():
            layout = self.layouts[instance_id]
            for number in range(joystick.get_numbuttons()):
                button = layout.button(number)
                if button is not None and joystick.get_button(number):
                    self.raw.joy_down.add(button)
            for number in range(joystick.get_numaxes()):
                axis = layout.axis(number)
                if axis is not None:
                    self.raw.joy_axes[axis] = joystick.get_axis(number)
            for hat in range(joystick.get_numhats()):
                self._hats[(instance_id, hat)] = joystick.get_hat(hat)
                self.raw.joy_down |= layout.hat_buttons(hat, joystick.get_hat(hat))
