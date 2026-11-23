from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pygame

class EventType:
    QUIT = pygame.QUIT
    KEYDOWN = pygame.KEYDOWN
    TEXTINPUT = pygame.TEXTINPUT
    MOUSEBUTTONDOWN = pygame.MOUSEBUTTONDOWN
    BUTTON_CLICK = pygame.event.custom_type()
    TEXTBOX_SUBMIT = pygame.event.custom_type()
    MESSAGE_RECEIVED = pygame.event.custom_type()
    CONNECTION_FAILED = pygame.event.custom_type()
    GAME_STARTED = pygame.event.custom_type()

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

    BACKSPACE = pygame.K_BACKSPACE
    DELETE = pygame.K_DELETE
    HOME = pygame.K_HOME
    END = pygame.K_END
    RETURN = pygame.K_RETURN

class Event:
    def __init__(self, type: int, data: dict[str, Any] | None = None):
        self.type = type
        self.dict = data or {}

    def get(self, key):
        return self.dict.get(key)

    @staticmethod
    def from_pygame(pygame_event: pygame.Event) -> Event:
        return Event(
            EventManager.get_instance().get_type_from_pygame(pygame_event.type),
            pygame_event.dict,
        )

class EventManager:
    __instance = None

    @staticmethod
    def get_instance() -> EventManager:
        if EventManager.__instance is None:
            EventManager()
        return EventManager.__instance

    def __init__(self):
        if EventManager.__instance != None:
            raise Exception("EventManager was initialized twice")
        EventManager.__instance = self

        self.event_types = []
        self.handlers = {}
        self.keyboard_owner = None

    @property
    def keyboard_captured(self) -> bool:
        return self.keyboard_owner is not None

    def capture_keyboard(self, owner: object) -> None:
        self.keyboard_owner = owner

    def release_keyboard(self, owner: object) -> None:
        if self.keyboard_owner is owner:
            self.keyboard_owner = None

    def custom_event_type(self) -> int:
        new_type = pygame.event.custom_type()
        self.event_types.append(new_type)
        return new_type

    def get_type_from_pygame(self, event_type) -> int:
        return event_type

    def get_events(self) -> list[Event]:
        ret = []
        for event in pygame.event.get():
            ret.append(Event.from_pygame(event))

        return ret

    def post(self, event: Event) -> bool:
        return pygame.event.post(pygame.Event(event.type, event.dict))

    def register_handler(
        self, type: int, handler: Callable[[Event], bool | None], priority: int = 0
    ) -> None:
        self.handlers.setdefault(type, [])
        self.handlers[type].append((priority, handler))
        self.handlers[type].sort(key=lambda registered_handler: registered_handler[0], reverse=True)

    def unregister_handler(self, type: int, handler: Callable[[Event], bool | None]) -> None:
        handlers = self.handlers.get(type, [])
        self.handlers[type] = [
            registered_handler
            for registered_handler in handlers
            if registered_handler[1] != handler
        ]

    def handle_events(self) -> None:
        for event in self.get_events():
            for _, handler in self.handlers.get(event.type, []):
                if handler(event):
                    break
    