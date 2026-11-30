from .menu import Menu
from client.ui.button import Button
import pygame

class MainMenu(Menu):
    def __init__(self):
        self.title_font = pygame.font.Font(size=30)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Play", pygame.Vector2(20, 20), pygame.Vector2(50, 30)),
            Button(pygame.color.Color(0, 255, 0), "Options", pygame.Vector2(20, 80), pygame.Vector2(50, 30)),
            Button(pygame.color.Color(0, 255, 0), "Quit", pygame.Vector2(20, 140), pygame.Vector2(50, 30))
        ]

    def draw(self, display: pygame.Surface):
        display.fill((0, 0, 0))
        title_surf = self.title_font.render("Very cool game", antialias=True, color=pygame.color.Color(255, 0, 0))
        display.blit(title_surf, (1280/2, 720/2))

        for button in self.buttons:
            button.draw(display)

    def update(self):
        for button in self.buttons:
            button.update()

    def close(self):
        pass
