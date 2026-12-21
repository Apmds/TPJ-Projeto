from collections.abc import Callable

from common.config import DEFAULT_HOST, DEFAULT_PORT, MIN_PLAYERS
from common.game.enums import PlayerRole
from common.net.messages import MessageType
from client.core.event_manager import Event, EventManager, EventType
from client.menus.menu import Menu
from client.net.network_client import NetworkClient
from client.renderer.renderer import Font
from common.util.vector import Vec2
from client.ui.button import Button


class WaitingMenu(Menu):
    def __init__(
        self,
        player_name="Player",
        network=None,
        winning_role=None,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        *,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
    ):
        super().__init__(change_menu, show_main_menu)
        self.title_font = Font(size=45)
        self.content_font = Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.players: dict[str, bool] = {}
        self.winning_role = PlayerRole(winning_role) if winning_role is not None else None
        self.event_manager = EventManager.get_instance()
        self.network = (
            network
            if network is not None
            else NetworkClient(self.player_name, host=host, port=port)
        )
        self.event_manager.register_handler(
            EventType.MESSAGE_RECEIVED, self.handle_message_event, priority=10
        )

        display_width = self.renderer.display.width
        display_height = self.renderer.display.height
        back_button_width = 120
        back_button_height = 50
        self.buttons = [
            Button(
                (0, 255, 0),
                "Back",
                Vec2(
                    (display_width - back_button_width) / 2,
                    display_height - back_button_height - 40,
                ),
                Vec2(back_button_width, back_button_height),
                on_click=lambda _: self.show_main_menu(),
            ),
            Button(
                (0, 255, 0),
                "Ready",
                Vec2((display_width - 120) / 2, 240),
                Vec2(120, 50),
                on_click=lambda _: self.set_ready(),
            ),
        ]

    def draw(self):
        self.draw_background()
        self.renderer.draw_text(
            self.title_font,
            "Waiting room",
            (self.renderer.display.width / 2, 60),
            (255, 255, 255),
            centered=True,
            ui=True,
        )

        if self.winning_role is not None:
            winner = self.winning_role.name.title()
            self.renderer.draw_text(
                self.content_font,
                f"{winner}s win!",
                (self.renderer.display.width / 2, 100),
                (220, 185, 138),
                centered=True,
                ui=True,
            )

        for index, (name, ready) in enumerate(self.players.items()):
            status = "Ready" if ready else "Not ready"
            self.renderer.draw_text(
                self.content_font,
                f"{name}: {status}",
                (self.renderer.display.width / 2, 180 + index * 40),
                (255, 255, 255),
                centered=True,
                ui=True,
            )

        missing = MIN_PLAYERS - len(self.players)
        if self.players and missing > 0:  # empty until the server sends the list
            ready_button = self.buttons[1]
            plural = "s" if missing > 1 else ""
            self.renderer.draw_text(
                self.content_font,
                f"Waiting for {missing} more player{plural}",
                (self.renderer.display.width / 2, ready_button.position.y + ready_button.height + 35),
                (180, 180, 180),
                centered=True,
                ui=True,
            )

        self.draw_buttons()

    def update(self):
        ready_button = self.buttons[1]
        ready_button.position = Vec2(
            (self.renderer.display.width - ready_button.width) / 2,
            180 + max(len(self.players), 1) * 40 + 20,
        )
        self.update_buttons()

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
