import pygame

from client.props.prop import Prop
from common.prop_data import PropData


class PropManager:
    def __init__(self, interaction_range=70):
        self.interaction_range = interaction_range
        self.props: list[Prop] = []

    def load_props(self, props: list[PropData]) -> None:
        self.props = [Prop(data) for data in props]

    def find_nearest(self, position: pygame.Vector2) -> Prop | None:
        nearest = None
        nearest_distance = self.interaction_range

        for prop in self.props:
            distance = prop.distance_to(position)
            if distance <= nearest_distance:
                nearest = prop
                nearest_distance = distance

        return nearest

    def update(self, dt: float) -> None:
        for prop in self.props:
            prop.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        for prop in self.props:
            prop.draw(surface)
