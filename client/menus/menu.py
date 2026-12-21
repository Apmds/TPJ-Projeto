from abc import ABC, abstractmethod
from collections.abc import Callable

from client.renderer.renderer import Renderer
from client.core.resource_loader import ImageResource, ResourceLoader
from client.ui.button import Button


class Menu(ABC):
    BACKGROUND_PATH = "background/bg.png"

    def __init__(
        self,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
    ):
        self.renderer = Renderer.get_instance()
        self.background = ResourceLoader.get_instance().get(
            self.BACKGROUND_PATH,
            ImageResource,
        ).surface
        self.buttons: list[Button] = []
        self.change_menu = change_menu
        self.show_main_menu = show_main_menu

    def draw_background(self):
        self.renderer.blit(
            self.background,
            (0, 0),
            scale=False,
            ui=True,
        )

    def draw(self):
        self.draw_background()
        self.draw_buttons()

    def update(self):
        self.update_buttons()

    def draw_buttons(self) -> None:
        for button in self.buttons:
            button.draw()

    def update_buttons(self) -> None:
        for button in self.buttons:
            button.update()

    @abstractmethod
    def close(self):
        raise NotImplementedError