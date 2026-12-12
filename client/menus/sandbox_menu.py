"""The game world with client-side physics and no server.

Run with `python -m client.main <name> --sandbox`. Loads the server's map image
directly and scatters random props, like the server does at round start.
"""
import random
from pathlib import Path

import pygame

from client.game_world import GameWorld
from client.renderer import Font, Renderer
from client.ui.button import Button
from common.map_data import MapData
from common.physics.materials import PLAYER_RADIUS
from common.prop_data import PropData
from common.prop_types import PROP_TYPES

from .menu import Menu

MAP_PATH = Path(__file__).resolve().parents[2] / "server" / "assets" / "map" / "map.png"
PROP_COUNT = 12


def random_prop(map_data: MapData) -> PropData:
    # same placement as server/game_state.py make_prop
    type_id = random.choice(list(PROP_TYPES))
    width, height = PROP_TYPES[type_id].size
    x, y = map_data.random_ground_point(width / 2, height / 2)
    return PropData(x, y, type_id)


class SandboxMenu(Menu):
    def __init__(self, player_name="Player"):
        self.renderer = Renderer.get_instance()
        self.title_font = Font(size=30)
        self.player_name = player_name
        self.world = GameWorld(player_name)

        map_data = MapData.from_image(MAP_PATH)
        self.world.player.position = pygame.Vector2(map_data.random_ground_point(PLAYER_RADIUS))
        self.world.load_map(map_data, [random_prop(map_data) for _ in range(PROP_COUNT)])
        self.world.camera.follow(self.world.player.position)

        self.buttons = [
            Button(
                pygame.color.Color(0, 255, 0),
                "Back",
                pygame.Vector2(20, 20),
                pygame.Vector2(85, 45),
                font_size=38,
            )
        ]

    def draw(self):
        self.world.draw(self.player_name)
        self.renderer.draw_text(self.title_font, "Sandbox", (1280 / 2, 40), pygame.Color(255, 255, 255), ui=True)
        for button in self.buttons:
            button.draw()

    def update(self):
        for button in self.buttons:
            button.update()
        self.world.update(1 / 60)

    def close(self):
        self.world.close()
