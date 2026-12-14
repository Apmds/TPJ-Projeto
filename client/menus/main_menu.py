from .menu import Menu
from client.ui.button import Button
import pygame

from client.renderer import Font

class MainMenu(Menu):
    def __init__(self):
        super().__init__()
        self.title_font = Font(size=80)

        button_width = 240
        button_height = 60
        button_spacing = 20
        button_x = (self.renderer.display.width - button_width) / 2
        first_button_y = 300

        self.buttons = [
            Button(
                pygame.color.Color(0, 255, 0),
                "Play",
                pygame.Vector2(button_x, first_button_y),
                pygame.Vector2(button_width, button_height),
            ),
            Button(
                pygame.color.Color(0, 255, 0),
                "Options",
                pygame.Vector2(button_x, first_button_y + button_height + button_spacing),
                pygame.Vector2(button_width, button_height),
            ),
            Button(
                pygame.color.Color(0, 255, 0),
                "Quit",
                pygame.Vector2(button_x, first_button_y + 2 * (button_height + button_spacing)),
                pygame.Vector2(button_width, button_height),
            ),
        ]

    def draw(self):
        self.draw_background()
        self.renderer.draw_text(
            self.title_font,
            "Hidey Pew-Pew",
            (self.renderer.display.width / 2, 100),
            pygame.Color(255, 255, 255),
            centered=True,
            ui=True,
        )

        for button in self.buttons:
            button.draw()

    def update(self):
        for button in self.buttons:
            button.position = pygame.Vector2((self.renderer.display.width - button.width) / 2, button.position.y)
            button.update()

    def close(self):
        pass
