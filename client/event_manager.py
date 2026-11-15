from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pygame

class EventType:
    QUIT = pygame.QUIT
    KEYDOWN = pygame.KEYDOWN
    BUTTON_CLICK = pygame.event.custom_type()
    MESSAGE_RECEIVED = pygame.event.custom_type()
    CONNECTION_FAILED = pygame.event.custom_type()

class EventKeys:
    UP = pygame.K_UP
    DOWN = pygame.K_DOWN
    LEFT = pygame.K_LEFT
    RIGHT = pygame.K_RIGHT
    
    W = pygame.K_w
    S = pygame.K_s
    A = pygame.K_a
    D = pygame.K_d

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

    def register_handler(self, type: int, handler: Callable[[Event], None]) -> None:
        self.handlers.setdefault(type, [])
        self.handlers[type].append(handler)

    def handle_events(self) -> None:
        for event in self.get_events():
            for handler in self.handlers.get(event.type, []):
                handler(event)
    