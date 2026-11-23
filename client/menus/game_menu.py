from client.event_manager import Event, EventManager, EventType
from client.game_world import GameWorld
from client.network_client import NetworkClient
from .menu import Menu
from client.ui.button import Button
from client.ui.text_box import TextBox
import pygame

from common.messages import PlayerRole

class GameMenu(Menu):
    def __init__(self, player_name="Player", role=None, network=None):
        self.title_font = pygame.font.Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.event_manager = EventManager.get_instance()
        self.world = GameWorld()
        self.role = role
        self.network = network if network is not None else NetworkClient(self.player_name)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Back", pygame.Vector2(20, 20), pygame.Vector2(50, 30))
        ]

    def draw(self, display: pygame.Surface):
        display.fill((0, 0, 0))
        title_surf = self.title_font.render("This is the game", antialias=True, color=pygame.color.Color(255, 0, 0))
        display.blit(title_surf, (1280/2, 720/2))

        try:
            role_name = PlayerRole(self.role).name.title()
        except (TypeError, ValueError):
            role_name = str(self.role)
        role_surf = self.title_font.render(f"Role: {role_name}", True, pygame.Color(255, 255, 255))
        display.blit(role_surf, (1280/2 - 50, 100))

        self.world.draw(display, self.player_name.decode("utf-8"))

        for button in self.buttons:
            button.draw(display)

    def update(self):
        for button in self.buttons:
            button.update()

        try:
            self.world.update(1 / 60)
            messages = self.network.update(self.world.player)
        except ConnectionError:
            self.connection_failed()
            return

        for message in messages:
            self.world.handle_message(message)

    def disconnect(self) -> None:
        self.network.disconnect()

    def leave(self) -> None:
        self.network.leave()

    def connection_failed(self) -> None:
        self.disconnect()
        self.event_manager.post(Event(EventType.CONNECTION_FAILED))

    def close(self) -> None:
        self.leave()
