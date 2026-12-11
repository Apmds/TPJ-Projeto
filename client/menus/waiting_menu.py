import pygame

from common.messages import MessageType, PlayerRole
from client.event_manager import Event, EventManager, EventType
from client.network_client import NetworkClient
from client.renderer import Font, Renderer
from .menu import Menu
from client.ui.button import Button


class WaitingMenu(Menu):
    def __init__(self, player_name="Player", network=None, winning_role=None):
        self.renderer = Renderer.get_instance()
        self.title_font = Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.players: dict[str, bool] = {}
        self.winning_role = PlayerRole(winning_role) if winning_role is not None else None
        self.event_manager = EventManager.get_instance()
        self.network = network if network is not None else NetworkClient(self.player_name)
        self.event_manager.register_handler(
            EventType.MESSAGE_RECEIVED, self.handle_message_event, priority=10
        )

        self.buttons = [
            Button(pygame.Color(0, 255, 0), "Back", pygame.Vector2(20, 100), pygame.Vector2(50, 30)),
            Button(pygame.Color(0, 255, 0), "Ready", pygame.Vector2(100, 20), pygame.Vector2(60, 30)),
        ]

    def draw(self):
        self.renderer.draw_text(self.title_font, "Waiting room", (20, 70), pygame.Color(255, 0, 0), ui=True)

        if self.winning_role is not None:
            winner = self.winning_role.name.title()
            self.renderer.draw_text(
                self.title_font,
                f"{winner}s win!",
                (1280 / 2, 100),
                pygame.Color(255, 255, 0),
                ui=True,
            )

        for index, (name, ready) in enumerate(self.players.items()):
            status = "Ready" if ready else "Not ready"
            self.renderer.draw_text(
                self.title_font, f"{name}: {status}", (20, 120 + index * 40), pygame.Color(255, 255, 255), ui=True
            )

        for button in self.buttons:
            button.draw()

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
            self.event_manager.post(Event(EventType.GAME_STARTED, {"roles": message.roles}))
            return True
        return False

    def set_ready(self):
        """Toggle this player's ready state.

        The current state comes from the server's player list, so a lost UDP
        message can't leave the client and server out of sync.
        """
        name = self.player_name.decode("utf-8", errors="replace")
        self.network.set_ready(not self.players.get(name, False))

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
