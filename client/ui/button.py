import pygame
from common.fsm import FSM, State, Transition
from client.event_manager import Event, EventManager, EventType
from client.renderer import Font, Renderer
from client.resource_loader import ImageResource, ResourceLoader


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


class Button:
    def __init__(
        self,
        color: pygame.Color,
        text: str,
        position: pygame.Vector2,
        size: pygame.Vector2,
        font_size: int = 34,
    ):
        self.text = text
        self.color = pygame.Color(color)
        self.rect = pygame.Rect(position.x, position.y, size.x, size.y)

        self.font = Font(size=font_size)
        self.renderer = Renderer.get_instance()
        self.event_manager = EventManager.get_instance()
        image_path = f"buttons/button_{int(size.x)}x{int(size.y)}.png"
        image_resource = ResourceLoader.get_instance().get(image_path, ImageResource)
        self.image = None if image_resource.empty else image_resource.surface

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
    def hover(self) -> bool:
        return self.fsm.current in (self.hover_state, self.held_down_state)

    @property
    def held_down(self) -> bool:
        return self.fsm.current == self.held_down_state

    def draw(self):
        if self.image is not None:
            self.renderer.blit(self.image, self.rect.topleft, scale=False, ui=True)
        else:
            if isinstance(self.fsm.current, ButtonState):
                background_color = self.fsm.current.get_color(self.color)
            else:
                background_color = pygame.Color(self.color)
            self.renderer.draw_rect(background_color, self.rect.topleft, self.rect.size, ui=True)
        self.renderer.draw_text(
            self.font,
            self.text,
            self.rect.center,
            pygame.Color(255, 255, 255),
            centered=True,
            ui=True,
        )

    def update(self):
        mouse_pos = pygame.mouse.get_pos()
        is_hover = self.rect.collidepoint(mouse_pos[0], mouse_pos[1])
        is_pressed = pygame.mouse.get_pressed()[0]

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
