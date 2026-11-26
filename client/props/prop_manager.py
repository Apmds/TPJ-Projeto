from random import randint

import pygame

from client.props.prop import Prop


class PropManager:
    def __init__(self, interaction_range=70):
        self.interaction_range = interaction_range
        self.props = []

    def load_props(self, props) -> None:
        self.props = [Prop(prop.x, prop.y, prop.width, prop.height) for prop in props]

    def find_nearest(self, position: pygame.Vector2) -> Prop | None:
        nearest = None
        nearest_distance = self.interaction_range

        for prop in self.props:
            distance = prop.distance_to(position)
            if distance <= nearest_distance:
                nearest = prop
                nearest_distance = distance

        return nearest

    def draw(self, surface: pygame.Surface) -> None:
        for prop in self.props:
            prop.draw(surface)
