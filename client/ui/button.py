from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

import pygame
from pygame.typing import ColorLike

from client.input.input_handler import InputHandler
from client.event_manager import Event, EventManager, EventMouse, EventType
from client.nine_patch import NinePatch
from client.renderer import Font, Renderer
from common.fsm import FSM, State, Transition
from common.vector import Vec2

DEFAULT_BUTTON_IMAGE = "buttons/button.png"
DEFAULT_BUTTON_MARGINS = (12, 12, 12, 15)


class ButtonState(State):
    def get_color(self, base_color: pygame.Color) -> pygame.Color:
        return pygame.Color(base_color)


class NormalState(ButtonState):
    def __init__(self) -> None:
        super().__init__("Normal")


class HoverState(ButtonState):
    def __init__(self) -> None:
        super().__init__("Hover")

    def get_color(self, base_color: pygame.Color) -> pygame.Color:
        color = pygame.Color(base_color)
        hsla = color.hsla
        color.hsla = (hsla[0], hsla[1], hsla[2] * 0.8, hsla[3])
        return color


class HeldDownState(ButtonState):
    def __init__(self) -> None:
        super().__init__("HeldDown")

    def get_color(self, base_color: pygame.Color) -> pygame.Color:
        color = pygame.Color(base_color)
        hsla = color.hsla
        color.hsla = (hsla[0], hsla[1], hsla[2] * 0.6, hsla[3])
        return color


WHITE = pygame.Color(255, 255, 255)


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
    text_color: pygame.Color = field(default_factory=lambda: pygame.Color(WHITE))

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
        color: ColorLike,
        text: str,
        position: Vec2,
        size: Vec2,
        font_size: int = 34,
        style: ButtonStyle= ButtonStyle.default(),
    ):
        self.text = text
        self.color = pygame.Color(color)
        self._position = (int(position.x), int(position.y))
        self._size = (int(size.x), int(size.y))

        self.font = Font(size=font_size)
        self.renderer = Renderer.get_instance()
        self.input = InputHandler.get_instance()
        self.event_manager = EventManager.get_instance()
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
            self.renderer.draw_nine_patch(patch, position, size, ui=True)
            text_center = patch.content_rect((position, size)).center
        else:
            if isinstance(self.fsm.current, ButtonState):
                background_color = self.fsm.current.get_color(self.color)
            else:
                background_color = pygame.Color(self.color)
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
                    self.event_manager.post(Event(EventType.BUTTON_CLICK, {"button": self}))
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
