from client.world.props.prop import Prop
from common.config import INTERACTION_RANGE
from common.game.prop_data import PropData
from common.util.vector import Vec2


class PropManager:
    def __init__(self, interaction_range: float = INTERACTION_RANGE):
        self.interaction_range = interaction_range
        self.props: list[Prop] = []

    def load_props(self, props: list[PropData]) -> None:
        self.props = [Prop(data) for data in props]

    def find_nearest(self, position: Vec2) -> Prop | None:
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

    def draw(self) -> None:
        for prop in self.props:
            prop.draw()
