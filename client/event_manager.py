from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pygame

class EventType:
    QUIT = pygame.QUIT
    KEYDOWN = pygame.KEYDOWN
    KEYUP = pygame.KEYUP
    TEXTINPUT = pygame.TEXTINPUT
    MOUSEBUTTONDOWN = pygame.MOUSEBUTTONDOWN
    MOUSEBUTTONUP = pygame.MOUSEBUTTONUP
    MOUSEMOTION = pygame.MOUSEMOTION
    WINDOWFOCUSLOST = pygame.WINDOWFOCUSLOST
    JOYBUTTONDOWN = pygame.JOYBUTTONDOWN
    JOYBUTTONUP = pygame.JOYBUTTONUP
    JOYAXISMOTION = pygame.JOYAXISMOTION
    JOYHATMOTION = pygame.JOYHATMOTION
    JOYDEVICEADDED = pygame.JOYDEVICEADDED
    JOYDEVICEREMOVED = pygame.JOYDEVICEREMOVED
    BUTTON_CLICK = pygame.event.custom_type()
    TEXTBOX_SUBMIT = pygame.event.custom_type()
    MESSAGE_RECEIVED = pygame.event.custom_type()
    CONNECTION_FAILED = pygame.event.custom_type()  # data: reason (str, optional)
    SERVER_JOINED = pygame.event.custom_type()  # data: menu (the ServerMenu whose connection got registered)
    GAME_STARTED = pygame.event.custom_type()
    PLAYER_DIED = pygame.event.custom_type()  # data: name (str) of the player that died
    GUN_SHOT = pygame.event.custom_type()  # data: shooter (name), shot_seq, position (muzzle), direction (unit Vector2)
    GAME_ENDED = pygame.event.custom_type()

class EventKeys:
    UP = pygame.K_UP
    DOWN = pygame.K_DOWN
    LEFT = pygame.K_LEFT
    RIGHT = pygame.K_RIGHT
    
    W = pygame.K_w
    S = pygame.K_s
    A = pygame.K_a
    D = pygame.K_d
    E = pygame.K_e
    G = pygame.K_g

    BACKSPACE = pygame.K_BACKSPACE
    DELETE = pygame.K_DELETE
    HOME = pygame.K_HOME
    END = pygame.K_END
    RETURN = pygame.K_RETURN
    ESCAPE = pygame.K_ESCAPE

    # the modifier keys themselves (see EventMods for the flags they set)
    MODIFIERS = frozenset({
        pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LALT, pygame.K_RALT,
    })

class EventMods:
    """Modifier key flags (the `mod` of key events). Each one covers both sides (left or right Ctrl)."""
    CTRL = pygame.KMOD_CTRL
    SHIFT = pygame.KMOD_SHIFT
    ALT = pygame.KMOD_ALT

class EventMouse:
    """Mouse button numbers (the `button` of mouse button events)."""
    LEFT = pygame.BUTTON_LEFT
    MIDDLE = pygame.BUTTON_MIDDLE
    RIGHT = pygame.BUTTON_RIGHT

class Event:
    def __init__(self, type: int, data: dict[str, Any] | None = None, transient: bool = False):
        self.type = type
        self.dict = data or {}
        # Transient events (native pygame ones: input, window, ...) are dropped if nobody consumes them this frame.
        self.transient = transient

    def get(self, key):
        return self.dict.get(key)

    @staticmethod
    def from_pygame(pygame_event: pygame.event.Event) -> Event:
        return Event(pygame_event.type, pygame_event.dict, transient=pygame_event.type < pygame.USEREVENT)

class EventManager:
    """Dispatches events using the pygame queue as the source.

    A handler returns True to consume an event. Unconsumed events stay pending
    and are redelivered on later frames until a handler consumes them, except
    transient events (raw pygame input), which are dropped after one frame.
    """

    __instance = None

    @staticmethod
    def get_instance() -> EventManager:
        if EventManager.__instance is None:
            EventManager()
        return EventManager.__instance

    def __init__(self):
        if EventManager.__instance is not None:
            raise Exception("EventManager was initialized twice")
        EventManager.__instance = self

        self.handlers: dict[int, list[tuple[int, Callable[[Event], bool | None]]]] = {}
        self.keyboard_owner = None
        self.pending_events: list[Event] = []

    @property
    def keyboard_captured(self) -> bool:
        return self.keyboard_owner is not None

    def capture_keyboard(self, owner: object) -> None:
        self.keyboard_owner = owner

    def release_keyboard(self, owner: object) -> None:
        if self.keyboard_owner is owner:
            self.keyboard_owner = None

    @staticmethod
    def start_text_input() -> None:
        pygame.key.start_text_input()

    @staticmethod
    def stop_text_input() -> None:
        pygame.key.stop_text_input()

    @staticmethod
    def get_ticks() -> int:
        return pygame.time.get_ticks()

    def get_events(self) -> list[Event]:
        """Previously unconsumed events first, then new ones from pygame."""
        events = self.pending_events
        self.pending_events = []
        events.extend(Event.from_pygame(e) for e in pygame.event.get())
        return events

    def discard_pending(self, type: int) -> None:
        """Drop unconsumed events of a type (e.g. stale messages from a finished session)."""
        self.pending_events = [e for e in self.pending_events if e.type != type]

    def post(self, event: Event) -> bool:
        return pygame.event.post(pygame.event.Event(event.type, event.dict))

    def register_handler(
        self, type: int, handler: Callable[[Event], bool | None], priority: int = 0
    ) -> None:
        handlers = self.handlers.setdefault(type, [])
        handlers.append((priority, handler))
        handlers.sort(key=lambda registered: registered[0], reverse=True)

    def unregister_handler(self, type: int, handler: Callable[[Event], bool | None]) -> None:
        self.handlers[type] = [
            registered
            for registered in self.handlers.get(type, [])
            if registered[1] != handler
        ]

    def handle_events(self) -> None:
        for event in self.get_events():
            consumed = False
            # Copy: handlers may (un)register handlers while running (menu changes).
            for _, handler in list(self.handlers.get(event.type, [])):
                if handler(event):
                    consumed = True
                    break
            if not consumed and not event.transient:
                self.pending_events.append(event)
