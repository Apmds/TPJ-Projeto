import ipaddress

import pygame

from client.renderer import Font
from client.ui.button import Button
from client.ui.text_box import TextBox
from .menu import Menu


class ServerMenu(Menu):
    DEFAULT_HOST = "127.0.0.1"
    DEFAULT_PORT = 50007

    def __init__(self, default_player_name=""):
        super().__init__()
        self.title_font = Font(size=45)
        self.error_font = Font(size=30)
        self.error_message = ""
        display_width = self.renderer.display.width
        display_height = self.renderer.display.height
        text_box_width = 420
        join_button_width = 120
        join_button_height = 50
        back_button_width = 120
        back_button_height = 50

        self.name_box = TextBox(
            pygame.Vector2((display_width - text_box_width) / 2, 160),
            pygame.Vector2(text_box_width, 40),
            placeholder="Player name",
            max_length=16,
        )
        self.name_box.text = default_player_name
        self.name_box.cursor_position = len(default_player_name)

        self.ip_box = TextBox(
            pygame.Vector2((display_width - text_box_width) / 2, 220),
            pygame.Vector2(text_box_width, 40),
            placeholder="Server IP (default: 127.0.0.1)",
            max_length=15,
        )

        self.buttons = [
            Button(
                pygame.Color(0, 255, 0),
                "Join",
                pygame.Vector2(
                    (display_width - join_button_width) / 2,
                    320,
                ),
                pygame.Vector2(join_button_width, join_button_height),
            ),
            Button(
                pygame.Color(0, 255, 0),
                "Back",
                pygame.Vector2(
                    (display_width - back_button_width) / 2,
                    display_height - back_button_height - 40,
                ),
                pygame.Vector2(back_button_width, back_button_height),
            ),
        ]

    def get_connection(self, button):
        if button.text != "Join":
            return None

        player_name = self.name_box.text.strip()
        if not player_name:
            self.error_message = "Enter a player name"
            return None
        if len(player_name.encode("utf-8")) > 16:
            self.error_message = "Player name must be 16 bytes or less"
            return None

        host = self.ip_box.text.strip() or self.DEFAULT_HOST
        try:
            ipaddress.IPv4Address(host)
        except ipaddress.AddressValueError:
            self.error_message = "Enter a valid IPv4 address"
            return None

        self.error_message = ""
        return host, self.DEFAULT_PORT, player_name

    def draw(self):
        self.draw_background()
        self.renderer.draw_text(
            self.title_font,
            "Join server",
            (self.renderer.display.width / 2, 60),
            pygame.Color(255, 255, 255),
            centered=True,
            ui=True,
        )

        self.name_box.draw()
        self.ip_box.draw()

        if self.error_message:
            self.renderer.draw_text(
                self.error_font,
                self.error_message,
                (self.renderer.display.width / 2, 285),
                pygame.Color(255, 80, 80),
                centered=True,
                ui=True,
            )

        for button in self.buttons:
            button.draw()

    def update(self):
        for button in self.buttons:
            button.update()

    def close(self):
        self.name_box.dispose()
        self.ip_box.dispose()
