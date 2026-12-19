import pygame

from client.event_manager import Event, EventManager, EventType, EventKeys
from client.renderer import Font, Renderer
from common.vector import Vec2


class TextBox:
    def __init__(
        self,
        position: Vec2,
        size: Vec2,
        placeholder: str = "",
        max_length: int = 16,
    ):
        self._position = (int(position.x), int(position.y))
        self._size = (int(size.x), int(size.y))
        self.placeholder = placeholder
        self.max_length = max_length
        self.text = ""
        self.cursor_position = 0
        self.focused = False
        self.font = Font(size=30)
        self.renderer = Renderer.get_instance()
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(
            EventType.MOUSEBUTTONDOWN, self._handle_mouse_down, priority=100
        )
        self.event_manager.register_handler(EventType.KEYDOWN, self._handle_key_down, priority=100)
        self.event_manager.register_handler(
            EventType.TEXTINPUT, self._handle_text_input, priority=100
        )

    def _handle_mouse_down(self, event: Event) -> bool:
        if event.get("button") != 1:
            return False

        position = event.get("pos")
        x, y = self._position
        width, height = self._size
        self.focused = (
            position is not None
            and x <= position[0] < x + width
            and y <= position[1] < y + height
        )
        if self.focused:
            self.cursor_position = len(self.text)
            self.event_manager.capture_keyboard(self)
            pygame.key.start_text_input()
        else:
            self.event_manager.release_keyboard(self)
            pygame.key.stop_text_input()
        return self.focused

    def _handle_key_down(self, event: Event) -> bool:
        if not self.focused:
            return False

        key = event.get("key")
        if key == EventKeys.BACKSPACE:
            if self.cursor_position > 0:
                self.text = self.text[: self.cursor_position - 1] + self.text[self.cursor_position :]
                self.cursor_position -= 1
        elif key == EventKeys.DELETE:
            self.text = self.text[: self.cursor_position] + self.text[self.cursor_position + 1 :]
        elif key == EventKeys.LEFT:
            self.cursor_position = max(0, self.cursor_position - 1)
        elif key == EventKeys.RIGHT:
            self.cursor_position = min(len(self.text), self.cursor_position + 1)
        elif key == EventKeys.HOME:
            self.cursor_position = 0
        elif key == EventKeys.END:
            self.cursor_position = len(self.text)
        elif key == EventKeys.RETURN:
            self.event_manager.post(Event(EventType.TEXTBOX_SUBMIT, {"text_box": self, "text": self.text}))
        else:
            return False
        return True

    def _handle_text_input(self, event: Event) -> bool:
        if not self.focused:
            return False

        text = event.get("text") or ""
        available_length = self.max_length - len(self.text)
        if available_length <= 0:
            return True

        text = text[:available_length]
        self.text = self.text[: self.cursor_position] + text + self.text[self.cursor_position :]
        self.cursor_position += len(text)
        return True

    def draw(self) -> None:
        background_color = pygame.Color(35, 35, 35)
        border_color = pygame.Color(255, 255, 255) if self.focused else pygame.Color(100, 100, 100)
        x, y = self._position
        width, height = self._size
        self.renderer.draw_rect(background_color, (x, y), (width, height), ui=True)
        self.renderer.draw_rect(border_color, (x, y), (width, height), width=2, ui=True)

        displayed_text = self.text or self.placeholder
        text_color = pygame.Color(255, 255, 255) if self.text else pygame.Color(150, 150, 150)
        text_area_x = x + 6
        text_area_y = y + 3
        text_area_height = height - 6
        text_height = self.font.measure(displayed_text).y
        self.renderer.draw_text(
            self.font,
            displayed_text,
            (text_area_x, text_area_y + text_area_height // 2 - text_height / 2),
            text_color,
            ui=True,
        )

        if self.focused and (pygame.time.get_ticks() // 500) % 2 == 0:
            cursor_x = text_area_x + self.font.measure(self.text[: self.cursor_position]).x
            # 2px-wide cursor bar
            self.renderer.draw_rect(border_color, (cursor_x - 1, text_area_y), (2, text_area_height), ui=True)

    def update(self) -> None:
        pass

    def dispose(self) -> None:
        self.event_manager.unregister_handler(EventType.MOUSEBUTTONDOWN, self._handle_mouse_down)
        self.event_manager.unregister_handler(EventType.KEYDOWN, self._handle_key_down)
        self.event_manager.unregister_handler(EventType.TEXTINPUT, self._handle_text_input)
        self.event_manager.release_keyboard(self)
        pygame.key.stop_text_input()