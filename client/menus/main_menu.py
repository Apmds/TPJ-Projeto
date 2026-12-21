from collections.abc import Callable

from client.input.input_handler import InputHandler
from client.menus.key_remap_menu import KeyRemapMenu
from client.menus.server_menu import ServerMenu
from .menu import Menu
from client.ui.button import Button

from client.renderer.renderer import Font
from common.util.vector import Vec2

class MainMenu(Menu):
    def __init__(
        self,
        input_handler: InputHandler,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
        quit_game: Callable[[], None],
    ):
        super().__init__(change_menu, show_main_menu)
        self.title_font = Font(size=80)

        button_width = 240
        button_height = 60
        button_spacing = 20
        button_x = (self.renderer.display.width - button_width) / 2
        first_button_y = 300

        self.buttons = [
            Button(
                (0, 255, 0),
                "Play",
                Vec2(button_x, first_button_y),
                Vec2(button_width, button_height),
                on_click=lambda _: self.change_menu(
                    ServerMenu(self.change_menu, self.show_main_menu)
                ),
            ),
            Button(
                (0, 255, 0),
                "Options",
                Vec2(button_x, first_button_y + button_height + button_spacing),
                Vec2(button_width, button_height),
                on_click=lambda _: self.change_menu(
                    KeyRemapMenu(
                        input_handler,
                        self.change_menu,
                        self.show_main_menu,
                    )
                ),
            ),
            Button(
                (0, 255, 0),
                "Quit",
                Vec2(button_x, first_button_y + 2 * (button_height + button_spacing)),
                Vec2(button_width, button_height),
                on_click=lambda _: quit_game(),
            ),
        ]

    def draw(self):
        self.draw_background()
        self.renderer.draw_text(
            self.title_font,
            "Hidey Pew-Pew",
            (self.renderer.display.width / 2, 100),
            (255, 255, 255),
            centered=True,
            ui=True,
        )

        self.draw_buttons()

    def update(self):
        for button in self.buttons:
            button.position = Vec2((self.renderer.display.width - button.width) / 2, button.position.y)
        self.update_buttons()

    def close(self):
        pass
