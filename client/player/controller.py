import pygame

from client.event_manager import EventManager, EventKeys

class PlayerController:
    BINDINGS = {
        EventKeys.W: (0, -1),  EventKeys.UP: (0, -1),
        EventKeys.S: (0, 1),   EventKeys.DOWN: (0, 1),
        EventKeys.A: (-1, 0),  EventKeys.LEFT: (-1, 0),
        EventKeys.D: (1, 0),   EventKeys.RIGHT: (1, 0),
    }

    def __init__(self, actor):
        self.actor = actor

    def update(self):
        if EventManager.get_instance().keyboard_captured:
            self.actor.move_dir = pygame.Vector2()
            return

        pressed = pygame.key.get_pressed()
        direction = pygame.Vector2()
        for key, (dx, dy) in self.BINDINGS.items():
            if pressed[key]:
                direction += (dx, dy)
        self.actor.move_dir = direction