from random import randint

from common.protocol import Message, MessageType
from player.controller import PlayerController
from player.player import Player
from pathlib import Path          # new import
from game_map import GameMap      # new import


MAP_PATH = Path(__file__).resolve().parent / "assets" / "map" / "map.png"   
TILESET_PATH = Path(__file__).resolve().parent / "assets" / "tileset" / "tileset.png"

class GameWorld:
    def __init__(self):
        self.map = GameMap(MAP_PATH, TILESET_PATH) # new
        self.player = Player(
            randint(100, 1180),
            randint(100, 620),
            randint(0, 255),
            randint(0, 255),
            randint(0, 255),
        )
        self.controller = PlayerController(self.player)
        self.players: dict[str, Player] = {}

    def update(self, dt: float) -> None:
        self.controller.update()
        self.player.update(dt)

    def handle_message(self, message: Message) -> None:
        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = {
                name: self.players.get(name, Player())
                for name, ready in message.players
            }
            return

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            player = self.players.setdefault(name, Player())
            player.pos.update(*message.position)
            player.color = message.color

    def draw(self, display, local_player_name: str) -> None:
        self.map.draw(display) # new
        for name, player in self.players.items():
            if name != local_player_name:
                player.draw(display)

        self.player.draw(display)
