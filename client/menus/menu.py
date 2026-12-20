from abc import ABC, abstractmethod

from client.renderer.renderer import Renderer
from client.resource_loader import ImageResource, ResourceLoader


class Menu(ABC):
    BACKGROUND_PATH = "background/bg.png"

    def __init__(self):
        self.renderer = Renderer.get_instance()
        self.background = ResourceLoader.get_instance().get(
            self.BACKGROUND_PATH,
            ImageResource,
        ).surface

    def draw_background(self):
        self.renderer.blit(
            self.background,
            (0, 0),
            scale=False,
            ui=True,
        )

    @abstractmethod
    def draw(self):
        raise NotImplemented

    @abstractmethod
    def update(self):
        raise NotImplemented

    @abstractmethod
    def close(self):
        raise NotImplemented