from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import ClassVar

from client.input.input_handler import InputHandler
from client.core.event_manager import EventMouse
from client.renderer.nine_patch import NinePatch
from client.renderer.constants import Color
from client.renderer.renderer import Font, Renderer
from common.util.fsm import FSM, State, Transition
from common.util.vector import Vec2

DEFAULT_BUTTON_IMAGE = "buttons/button.png"
DEFAULT_BUTTON_MARGINS = (12, 12, 12, 15)


class ButtonState(State):
    def get_color(self, base_color: Color) -> Color:
        return Renderer.make_color(base_color)


class NormalState(ButtonState):
    def __init__(self) -> None:
        super().__init__("Normal")


class HoverState(ButtonState):
    def __init__(self) -> None:
        super().__init__("Hover")

    def get_color(self, base_color: Color) -> Color:
        return Renderer.darken_color(base_color, 0.8)


class HeldDownState(ButtonState):
    def __init__(self) -> None:
        super().__init__("HeldDown")

    def get_color(self, base_color: Color) -> Color:
        return Renderer.darken_color(base_color, 0.6)


WHITE: Color = Renderer.make_color((255, 255, 255))


@dataclass
class ButtonStyle:
    """How a button looks in each state, like a Godot StyleBox per state.

    A missing `hover` or `pressed` patch is `normal` darkened the same way the
    plain-color buttons are. With no `normal` patch, the button is drawn as a
    flat rect of its color.
    """

    normal: NinePatch | None = None
    hover: NinePatch | None = None
    pressed: NinePatch | None = None
    text_color: Color = field(default_factory=lambda: Renderer.make_color(WHITE))

    __default: ClassVar[ButtonStyle | None] = None

    def __post_init__(self) -> None:
        if self.normal is not None:
            if self.hover is None:
                self.hover = self.normal.tinted(HoverState().get_color(WHITE))
            if self.pressed is None:
                self.pressed = self.normal.tinted(HeldDownState().get_color(WHITE))

    @classmethod
    def default(cls) -> ButtonStyle:
        """The game's standard button frame (shared by every button using it)."""
        if cls.__default is None:
            cls.__default = cls(NinePatch(DEFAULT_BUTTON_IMAGE, DEFAULT_BUTTON_MARGINS))
        return cls.__default

    def patch_for(self, state: State) -> NinePatch | None:
        if isinstance(state, HeldDownState):
            return self.pressed
        if isinstance(state, HoverState):
            return self.hover
        return self.normal


class Button:
    def __init__(
        self,
        color: Color,
        text: str,
        position: Vec2,
        size: Vec2,
        font_size: int = 34,
        style: ButtonStyle= ButtonStyle.default(),
        on_click: Callable[[Button], None] | None = None,
    ):
        self.text = text
        self.color = Renderer.make_color(color)
        self._position = (int(position.x), int(position.y))
        self._size = (int(size.x), int(size.y))
        self.on_click = on_click

        self.font = Font(size=font_size)
        self.renderer = Renderer.get_instance()
        self.input = InputHandler.get_instance()
        self.style = style

        # FSM setup
        self.normal_state = NormalState()
        self.hover_state = HoverState()
        self.held_down_state = HeldDownState()

        states = [self.normal_state, self.hover_state, self.held_down_state, State("End")]
        transitions = {
            "mouse_enter": Transition(self.normal_state, self.hover_state),
            "mouse_down_enter": Transition(self.normal_state, self.held_down_state),
            "mouse_leave": Transition(self.hover_state, self.normal_state),
            "mouse_down": Transition(self.hover_state, self.held_down_state),
            "mouse_up": Transition(self.held_down_state, self.hover_state),
            "mouse_leave_held": Transition(self.held_down_state, self.normal_state),
        }
        self.fsm = FSM(states, transitions)
        self._pressed_inside = False
        self._was_pressed = False

    @property
    def position(self) -> Vec2:
        return Vec2(self._position)
    
    @position.setter
    def position(self, position):
        self._position = (int(position[0]), int(position[1]))

    @property
    def size(self) -> Vec2:
        return Vec2(self._size)

    @size.setter
    def size(self, size):
        self._size = (int(size.x), int(size.y))

    @property
    def width(self):
        return self._size[0]

    @property
    def height(self):
        return self._size[1]

    @property
    def center_y(self) -> int:
        return self._position[1] + self.height // 2

    @property
    def hover(self) -> bool:
        return self.fsm.current in (self.hover_state, self.held_down_state)

    @property
    def held_down(self) -> bool:
        return self.fsm.current == self.held_down_state

    def draw(self):
        position = self._position
        size = self._size
        patch = self.style.patch_for(self.fsm.current)
        if patch is not None:
            patch.draw(position, size, ui=True)
            text_center = patch.content_rect((position, size)).center
        else:
            if isinstance(self.fsm.current, ButtonState):
                background_color = self.fsm.current.get_color(self.color)
            else:
                background_color = Renderer.make_color(self.color)
            self.renderer.draw_rect(background_color, position, size, ui=True)
            text_center = (position[0] + size[0] // 2, position[1] + size[1] // 2)
        self.renderer.draw_text(
            self.font,
            self.text,
            text_center,
            self.style.text_color,
            centered=True,
            ui=True,
        )

    def update(self):
        mouse_pos = self.input.mouse_position()
        x, y = self._position
        width, height = self._size
        is_hover = x <= mouse_pos[0] < x + width and y <= mouse_pos[1] < y + height
        is_pressed = self.input.is_mouse_button_pressed(EventMouse.LEFT)

        event = None
        clicked = False

        if is_pressed:
            if not self._was_pressed and is_hover:
                self._pressed_inside = True

            if self.fsm.current == self.normal_state:
                if is_hover:
                    event = "mouse_down_enter"
            elif self.fsm.current == self.hover_state:
                if not is_hover:
                    event = "mouse_leave"
                else:
                    event = "mouse_down"
            elif self.fsm.current == self.held_down_state:
                if not is_hover:
                    self._pressed_inside = False
                    event = "mouse_leave_held"
        else:
            if self.fsm.current == self.held_down_state:
                if self._pressed_inside and is_hover:
                    clicked = True
                self._pressed_inside = False
                event = "mouse_up"
            elif self.fsm.current == self.hover_state:
                if not is_hover:
                    event = "mouse_leave"
            elif self.fsm.current == self.normal_state:
                if is_hover:
                    event = "mouse_enter"

        self.fsm.update(event, self)
        self._was_pressed = is_pressed
        if clicked and self.on_click is not None:
            self.on_click(self)
