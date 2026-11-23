from random import randint

import pygame

from client.props.prop import Prop


class PropManager:
    def __init__(self, count=12, world_size=(1280, 720), interaction_range=70):
        self.world_width, self.world_height = world_size
        self.interaction_range = interaction_range
        self.props = [
            Prop(
                randint(40, self.world_width - 40),
                randint(40, self.world_height - 40),
                randint(12, 32),
                randint(12, 32),
            )
            for _ in range(count)
        ]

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
