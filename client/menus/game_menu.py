from .menu import Menu
from ui.button import Button
import pygame

class GameMenu(Menu):
    def __init__(self):
        self.title_font = pygame.font.Font(size=30)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Back", pygame.Vector2(20, 20), pygame.Vector2(50, 30))
        ]

    def draw(self, display: pygame.Surface):
        display.fill((0, 0, 0))
        title_surf = self.title_font.render("This is the game", antialias=True, color=pygame.color.Color(255, 0, 0))
        display.blit(title_surf, (1280/2, 720/2))

        for button in self.buttons:
            button.draw(display)

    def update(self):
        for button in self.buttons:
            button.update()
