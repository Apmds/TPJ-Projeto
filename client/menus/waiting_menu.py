import pygame

from common.messages import MessageType
from client.event_manager import Event, EventManager, EventType
from client.network_client import NetworkClient
from .menu import Menu
from client.ui.button import Button


class WaitingMenu(Menu):
    def __init__(self, player_name="Player"):
        self.title_font = pygame.font.Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.players: dict[str, bool] = {}
        self.event_manager = EventManager.get_instance()
        self.network = NetworkClient(self.player_name)
        self.event_manager.register_handler(
            EventType.MESSAGE_RECEIVED, self.handle_message_event, priority=10
        )

        self.buttons = [
            Button(pygame.Color(0, 255, 0), "Back", pygame.Vector2(20, 100), pygame.Vector2(50, 30)),
            Button(pygame.Color(0, 255, 0), "Ready", pygame.Vector2(100, 20), pygame.Vector2(60, 30)),
        ]

    def draw(self, display: pygame.Surface):
        display.fill((0, 0, 0))
        title = self.title_font.render("Waiting room", True, pygame.Color(255, 0, 0))
        display.blit(title, (20, 70))

        for index, (name, ready) in enumerate(self.players.items()):
            status = "Ready" if ready else "Not ready"
            text = self.title_font.render(f"{name}: {status}", True, pygame.Color(255, 255, 255))
            display.blit(text, (20, 120 + index * 40))

        for button in self.buttons:
            button.draw(display)

    def update(self):
        for button in self.buttons:
            button.update()

        try:
            self.network.update()
        except ConnectionError:
            self.connection_failed()

    def handle_message_event(self, event: Event) -> bool:
        message = event.get("message")
        if message is None:
            return False

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = dict(message.players)
        elif message.message_type is MessageType.PLAYER_ROLE_ASSIGN:
            role = message.roles.get(self.player_name.decode("utf-8", errors="replace"))
            self.event_manager.post(Event(EventType.GAME_STARTED, {"role": role}))
            return True
        return False

    def set_ready(self):
        self.network.set_ready()

    def transfer_network(self):
        network = self.network
        self.network = None
        return network

    def disconnect(self):
        if self.network is not None:
            self.network.disconnect()
            self.network = None

    def leave(self):
        if self.network is not None:
            self.network.leave()
            self.network = None

    def connection_failed(self):
        self.disconnect()
        self.event_manager.post(Event(EventType.CONNECTION_FAILED))

    def close(self):
        self.event_manager.unregister_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
        self.leave()
