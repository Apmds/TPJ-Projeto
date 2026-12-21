from collections.abc import Callable

from client.input.actions import InputAction
from client.input.bindings import (InputBinding, JoyAxisBinding, JoyButtonBinding)
from client.input.input_handler import InputHandler
from client.input.input_settings import save_input_map
from client.menus.menu import Menu
from client.renderer.renderer import Font
from client.ui.button import Button
from common.util.vector import Vec2


class KeyRemapMenu(Menu):
    def __init__(
        self,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
    ):
        super().__init__(change_menu, show_main_menu)
        self.input_handler = InputHandler.get_instance()
        self.input_map = self.input_handler.input_map
        self.title_font = Font(size=52)
        self.label_font = Font(size=27)
        self.hint_font = Font(size=20)
        self.status_font = Font(size=22)
        self.status = ""
        self.listening_button: Button | None = None
        self.binding_buttons: dict[Button, tuple[InputAction, InputBinding]] = {}
        self.rows: list[tuple[InputAction, list[Button]]] = []

        self.back_button = self.button(
            "Back",
            170,
            52,
            lambda _: self.show_main_menu(),
        )
        self.reset_button = self.button(
            "Reset all defaults",
            220,
            52,
            self.reset_defaults,
        )
        self.build_rows()

    def button(
        self,
        text: str,
        width: int,
        height: int,
        on_click: Callable[[Button], None],
    ) -> Button:
        return Button(
            (0, 255, 0),
            text,
            Vec2(0, 0),
            Vec2(width, height),
            font_size=26,
            on_click=on_click,
        )

    def build_rows(self) -> None:
        self.binding_buttons.clear()
        self.rows.clear()

        display_order = (
            InputAction.MOVE_UP,
            InputAction.MOVE_DOWN,
            InputAction.MOVE_LEFT,
            InputAction.MOVE_RIGHT,
            InputAction.SHOOT,
            InputAction.MORPH,
            InputAction.AIM_UP,
            InputAction.AIM_DOWN,
            InputAction.AIM_LEFT,
            InputAction.AIM_RIGHT,
        )
        for action in display_order:
            bindings = self.input_map.bindings(action)
            if not bindings:
                continue

            buttons = []
            for binding in bindings:
                button = self.button(
                    binding.label(),
                    190,
                    40,
                    self.handle_binding_click,
                )
                buttons.append(button)
                self.binding_buttons[button] = (action, binding)
            self.rows.append((action, buttons))

        self.buttons = [
            button
            for _, row_buttons in self.rows
            for button in row_buttons
        ] + [self.back_button, self.reset_button]

    def layout_buttons(self) -> None:
        center_x = self.renderer.display.width / 2
        row_top = 172
        row_height = 42
        column_starts = {
            "keyboard": center_x - 300,
            "controller": center_x + 135,
        }

        for row_index, (_, buttons) in enumerate(self.rows):
            column_indices = {"keyboard": 0, "controller": 0}
            for button in buttons:
                _, binding = self.binding_buttons[button]
                column = "controller" if isinstance(binding, (JoyButtonBinding, JoyAxisBinding)) else "keyboard"
                button_index = column_indices[column]
                button.position = Vec2(
                    column_starts[column] + button_index * 198,
                    row_top + row_index * row_height,
                )
                column_indices[column] += 1

        bottom_y = self.renderer.display.height - 68
        self.back_button.position = Vec2(center_x - 205, bottom_y)
        self.reset_button.position = Vec2(center_x + 25, bottom_y)

    def handle_binding_click(self, button: Button) -> None:
        binding_info = self.binding_buttons.get(button)
        if binding_info is not None:
            action, old_binding = binding_info
            self.listening_button = button
            self.status = "Press a key, mouse button, or controller input. Press escape to cancel."
            button.text = "Press a key..."

            def rebind(new_binding: InputBinding | None) -> None:
                if new_binding is None:
                    self.listening_button = None
                    self.status = ""
                    button.text = old_binding.label()
                    return

                self.input_map.rebind(action, old_binding, new_binding)
                save_input_map(self.input_map)
                self.listening_button = None
                self.status = ""
                self.build_rows()

            self.input_handler.listen_for_binding(rebind)

    def reset_defaults(self, _button: Button) -> None:
        self.input_handler.cancel_listening()
        self.listening_button = None
        self.status = ""
        self.input_map.reset_defaults()
        save_input_map(self.input_map)
        self.build_rows()

    def draw(self):
        self.draw_background()
        center_x = self.renderer.display.width / 2
        self.renderer.draw_text(
            self.title_font,
            "Key bindings",
            (center_x, 58),
            (255, 255, 255),
            centered=True,
            ui=True,
        )
        self.renderer.draw_text(
            self.hint_font,
            "Select a binding and press the input you want. Press escape to cancel.",
            (center_x, 98),
            (230, 230, 230),
            centered=True,
            ui=True,
        )

        self.renderer.draw_text(
            self.hint_font,
            "Keyboard / Mouse",
            (center_x - 106, 140),
            (230, 230, 230),
            centered=True,
            ui=True,
        )
        self.renderer.draw_text(
            self.hint_font,
            "Controller",
            (center_x + 329, 140),
            (230, 230, 230),
            centered=True,
            ui=True,
        )

        label_x = center_x - 520
        for index, (action, _) in enumerate(self.rows):
            self.renderer.draw_text(
                self.label_font,
                action.name.replace("_", " ").title(),
                (label_x, 178 + index * 42),
                (255, 255, 255),
                ui=True,
            )

        if self.status:
            self.renderer.draw_text(
                self.status_font,
                self.status,
                (center_x, self.renderer.display.height - 102),
                (255, 240, 120),
                centered=True,
                ui=True,
            )

        self.draw_buttons()

    def update(self):
        self.layout_buttons()
        self.update_buttons()

    def close(self):
        self.input_handler.cancel_listening()
