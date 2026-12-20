import ipaddress
import time

import pygame

from client.event_manager import Event, EventManager, EventType
from client.network_client import NetworkClient
from client.renderer import Font
from client.ui.button import Button
from client.ui.text_box import TextBox
from .menu import Menu


class ServerMenu(Menu):
    DEFAULT_HOST = "127.0.0.1"
    DEFAULT_PORT = 50007

    def __init__(self):
        super().__init__()
        self.title_font = Font(size=45)
        self.error_font = Font(size=30)
        self.error_message = ""
        self.status_message = ""
        self.event_manager = EventManager.get_instance()
        # connection being attempted (Host): handed to the waiting room once registered
        self.network: NetworkClient | None = None
        self.player_name = ""
        self.connect_deadline = 0.0
        self.joined = False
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
        self.name_box.text = ""
        self.name_box.cursor_position = len("")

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
                "Host",
                pygame.Vector2(
                    (display_width - join_button_width) / 2,
                    390,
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

    @property
    def connecting(self) -> bool:
        return self.network is not None

    def get_connection(self, button):
        if button.text != "Join" or self.connecting:
            return None

        player_name = self.validated_name()
        if player_name is None:
            return None

        host = self.ip_box.text.strip() or self.DEFAULT_HOST
        try:
            ipaddress.IPv4Address(host)
        except ipaddress.AddressValueError:
            self.error_message = "Enter a valid IPv4 address"
            return None

        self.error_message = ""
        return host, self.DEFAULT_PORT, player_name

    def get_host_request(self, button) -> str | None:
        """The player name to host with if `button` is Host and the name is valid."""
        if button.text != "Host" or self.connecting:
            return None
        player_name = self.validated_name()
        if player_name is not None:
            self.error_message = ""
        return player_name

    def validated_name(self) -> str | None:
        player_name = self.name_box.text.strip()
        if not player_name:
            self.error_message = "Enter a player name"
            return None
        if len(player_name.encode("utf-8")) > 16:
            self.error_message = "Player name must be 16 bytes or less"
            return None
        return player_name

    def connect(self, player_name: str, host: str, port: int, timeout: float) -> None:
        """Start registering with a server; SERVER_JOINED is posted on success,
        CONNECTION_FAILED if it fails or takes longer than `timeout` seconds."""
        self.player_name = player_name
        self.network = NetworkClient(player_name.encode("utf-8"), host=host, port=port)
        self.connect_deadline = time.monotonic() + timeout
        self.joined = False
        self.error_message = ""
        self.status_message = "Connecting..."

    def connection_failed(self, reason: str) -> None:
        """Drop the attempt (if any) and show why."""
        self.stop_connecting()
        self.error_message = reason

    def stop_connecting(self) -> None:
        if self.network is not None:
            self.network.leave()
            self.network = None
        self.status_message = ""

    def transfer_network(self) -> NetworkClient | None:
        network = self.network
        self.network = None
        self.status_message = ""
        return network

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

        if self.error_message or self.status_message:
            self.renderer.draw_text(
                self.error_font,
                self.error_message or self.status_message,
                (self.renderer.display.width / 2, 285),
                pygame.Color(255, 80, 80) if self.error_message else pygame.Color(255, 255, 255),
                centered=True,
                ui=True,
            )

        for button in self.buttons:
            button.draw()

    def update(self):
        for button in self.buttons:
            button.update()
        self.update_connection()

    def update_connection(self) -> None:
        if self.network is None or self.joined:
            return
        try:
            self.network.update()
        except ConnectionError as error:
            self.event_manager.post(Event(EventType.CONNECTION_FAILED, {"reason": str(error)}))
            self.stop_connecting()
            return

        if self.network.registered:
            self.joined = True  # post once: Game takes the connection on its next frame
            self.event_manager.post(Event(EventType.SERVER_JOINED, {"menu": self}))
        elif time.monotonic() >= self.connect_deadline:
            self.event_manager.post(Event(EventType.CONNECTION_FAILED, {"reason": "Server did not respond"}))
            self.stop_connecting()

    def close(self):
        self.stop_connecting()
        self.name_box.dispose()
        self.ip_box.dispose()
