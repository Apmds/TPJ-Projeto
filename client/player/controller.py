import pygame

from client.event_manager import EventManager

class PlayerController:
    BINDINGS = {
        pygame.K_w: (0, -1),  pygame.K_UP: (0, -1),
        pygame.K_s: (0, 1),   pygame.K_DOWN: (0, 1),
        pygame.K_a: (-1, 0),  pygame.K_LEFT: (-1, 0),
        pygame.K_d: (1, 0),   pygame.K_RIGHT: (1, 0),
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