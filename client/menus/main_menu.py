from .menu import Menu
from client.ui.button import Button
import pygame

from client.renderer import Font, Renderer

class MainMenu(Menu):
    def __init__(self):
        self.renderer = Renderer.get_instance()
        self.title_font = Font(size=30)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Play", pygame.Vector2(20, 20), pygame.Vector2(50, 30)),
            Button(pygame.color.Color(0, 255, 0), "Options", pygame.Vector2(20, 80), pygame.Vector2(50, 30)),
            Button(pygame.color.Color(0, 255, 0), "Quit", pygame.Vector2(20, 140), pygame.Vector2(50, 30))
        ]

    def draw(self):
        self.renderer.draw_text(self.title_font, "Very cool game", (1280/2, 720/2), pygame.Color(255, 0, 0), ui=True)

        for button in self.buttons:
            button.draw()

    def update(self):
        for button in self.buttons:
            button.update()

    def close(self):
        pass
