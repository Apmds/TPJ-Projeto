import ipaddress
from collections.abc import Callable

from client.menus.menu import Menu
from client.menus.waiting_menu import WaitingMenu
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
    ):
        super().__init__(change_menu, show_main_menu)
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
                (0, 255, 0),
                "Join",
                Vec2(
                    (display_width - join_button_width) / 2,
                    320,
                ),
                Vec2(join_button_width, join_button_height),
                on_click=lambda _: self.join_server(),
            ),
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
        ]

    def get_connection(self) -> tuple[str, int, str] | None:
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

    def join_server(self) -> None:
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

        if self.error_message:
            self.renderer.draw_text(
                self.error_font,
                self.error_message,
                (self.renderer.display.width / 2, 285),
                (255, 80, 80),
                centered=True,
                ui=True,
            )

        self.draw_buttons()

    def update(self):
        self.update_buttons()

    def close(self):
        self.name_box.dispose()
        self.ip_box.dispose()
