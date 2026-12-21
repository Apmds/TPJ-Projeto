import ipaddress
import time
from collections.abc import Callable

from client.core.event_manager import Event, EventManager, EventType
from client.menus.menu import Menu
from client.menus.waiting_menu import WaitingMenu
from client.net.network_client import NetworkClient
from client.renderer.renderer import Font
from client.ui.button import Button
from client.ui.text_box import TextBox
from common.config import DEFAULT_HOST as DEFAULT_SERVER_HOST
from common.config import DEFAULT_PORT as DEFAULT_SERVER_PORT
from common.util.vector import Vec2


class ServerMenu(Menu):
    DEFAULT_HOST = DEFAULT_SERVER_HOST
    DEFAULT_PORT = DEFAULT_SERVER_PORT

    def __init__(
        self,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
        host_game: Callable[["ServerMenu", str], None],
    ):
        super().__init__(change_menu, show_main_menu)
        self.host_game = host_game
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
            Vec2((display_width - text_box_width) / 2, 160),
            Vec2(text_box_width, 40),
            placeholder="Player name",
            max_length=16,
        )
        self.name_box.text = ""
        self.name_box.cursor_position = len("")

        self.ip_box = TextBox(
            Vec2((display_width - text_box_width) / 2, 220),
            Vec2(text_box_width, 40),
            placeholder=f"Server IP (default: {self.DEFAULT_HOST})",
            max_length=15,
        )

        self.buttons = [
            Button(
                "Join",
                Vec2(
                    (display_width - join_button_width) / 2,
                    320,
                ),
                Vec2(join_button_width, join_button_height),
                on_click=lambda _: self.join_server(),
            ),
            Button(
                "Host",
                Vec2(
                    (display_width - join_button_width) / 2,
                    390,
                ),
                Vec2(join_button_width, join_button_height),
                on_click=lambda _: self.request_host(),
            ),
            Button(
                "Back",
                Vec2(
                    (display_width - back_button_width) / 2,
                    display_height - back_button_height - 40,
                ),
                Vec2(back_button_width, back_button_height),
                on_click=lambda _: self.show_main_menu(),
            ),
        ]

    @property
    def connecting(self) -> bool:
        return self.network is not None

    def get_connection(self) -> tuple[str, int, str] | None:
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

    def validated_name(self) -> str | None:
        player_name = self.name_box.text.strip()
        if not player_name:
            self.error_message = "Enter a player name"
            return None
        if len(player_name.encode("utf-8")) > 16:
            self.error_message = "Player name must be 16 bytes or less"
            return None
        return player_name

    def join_server(self) -> None:
        if self.connecting:
            return  # a Host attempt is in progress
        connection = self.get_connection()
        if connection is None:
            return

        host, port, player_name = connection
        self.change_menu(
            WaitingMenu(
                player_name,
                host=host,
                port=port,
                change_menu=self.change_menu,
                show_main_menu=self.show_main_menu,
            )
        )

    def request_host(self) -> None:
        """Ask the game to spawn a local server and join it with the typed name."""
        if self.connecting:
            return
        player_name = self.validated_name()
        if player_name is None:
            return
        self.error_message = ""
        self.host_game(self, player_name)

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
            (255, 255, 255),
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
                (255, 80, 80) if self.error_message else (255, 255, 255),
                centered=True,
                ui=True,
            )

        self.draw_buttons()

    def update(self):
        self.update_buttons()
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
