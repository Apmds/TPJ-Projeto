import pygame

from client.input.actions import InputAction
from client.input.bindings import InputBinding, KeyBinding
from client.input.input_handler import InputHandler
from client.menus.menu import Menu
from client.renderer import Font
from client.ui.button import Button


class KeyRemapMenu(Menu):
    def __init__(self, input_handler: InputHandler):
        super().__init__()
        self.input_handler = input_handler
        self.input_map = input_handler.input_map
        self.title_font = Font(size=52)
        self.label_font = Font(size=27)
        self.hint_font = Font(size=20)
        self.status_font = Font(size=22)
        self.status = ""
        self.listening_button: Button | None = None
        self.binding_buttons: dict[Button, tuple[InputAction, KeyBinding]] = {}
        self.rows: list[tuple[InputAction, list[Button]]] = []

        self.back_button = self.button("Back", 170, 52)
        self.reset_button = self.button("Reset all defaults", 220, 52)
        self.build_rows()

    def button(self, text: str, width: int, height: int) -> Button:
        return Button(
            pygame.Color(0, 255, 0),
            text,
            pygame.Vector2(0, 0),
            pygame.Vector2(width, height),
            font_size=26,
        )

    def build_rows(self) -> None:
        self.binding_buttons.clear()
        self.rows.clear()

        for action in InputAction:
            bindings = [
                binding for binding in self.input_map.bindings(action)
                if isinstance(binding, KeyBinding)
            ]
            if not bindings:
                continue

            buttons = []
            for binding in bindings:
                button = self.button(binding.label(), 180, 44)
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
        row_top = 150
        row_height = 56
        binding_start_x = center_x + 5

        for index, (_, buttons) in enumerate(self.rows):
            y = row_top + index * row_height
            for button_index, button in enumerate(buttons):
                button.position = pygame.Vector2(binding_start_x + button_index * 194, y)

        bottom_y = self.renderer.display.height - 75
        self.back_button.position = pygame.Vector2(center_x - 205, bottom_y)
        self.reset_button.position = pygame.Vector2(center_x + 25, bottom_y)

    def handle_button_click(self, button: Button) -> bool:
        binding_info = self.binding_buttons.get(button)
        if binding_info is not None:
            action, old_binding = binding_info
            self.listening_button = button
            self.status = "Press a keyboard key. Escape cancels."
            button.text = "Press a key..."

            def rebind(new_binding: InputBinding | None) -> None:
                if new_binding is None:
                    self.listening_button = None
                    self.status = ""
                    button.text = old_binding.label()
                    return
                if not isinstance(new_binding, KeyBinding):
                    self.status = "Use a keyboard key."
                    self.input_handler.listen_for_binding(rebind)
                    return

                self.input_map.rebind(action, old_binding, new_binding)
                self.listening_button = None
                self.status = ""
                self.build_rows()

            self.input_handler.listen_for_binding(rebind)
            return True

        if button is self.reset_button:
            self.input_handler.cancel_listening()
            self.listening_button = None
            self.status = ""
            self.input_map.reset_defaults()
            self.build_rows()
            return True

        return False

    def draw(self):
        self.draw_background()
        center_x = self.renderer.display.width / 2
        self.renderer.draw_text(
            self.title_font,
            "Key bindings",
            (center_x, 58),
            pygame.Color(255, 255, 255),
            centered=True,
            ui=True,
        )
        self.renderer.draw_text(
            self.hint_font,
            "Click a binding, then press a key. Press escape to cancel.",
            (center_x, 108),
            pygame.Color(230, 230, 230),
            centered=True,
            ui=True,
        )

        label_x = center_x - 320
        for index, (action, _) in enumerate(self.rows):
            self.renderer.draw_text(
                self.label_font,
                action.name.replace("_", " ").title(),
                (label_x, 157 + index * 56),
                pygame.Color(255, 255, 255),
                ui=True,
            )

        if self.status:
            self.renderer.draw_text(
                self.status_font,
                self.status,
                (center_x, self.renderer.display.height - 112),
                pygame.Color(255, 240, 120),
                centered=True,
                ui=True,
            )

        for button in self.buttons:
            button.draw()

    def update(self):
        self.layout_buttons()
        for button in self.buttons:
            button.update()

    def close(self):
        self.input_handler.cancel_listening()
