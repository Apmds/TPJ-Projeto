import math
from random import randint
from pathlib import Path

import pygame

from common.messages import Message, MessageType
from common.prop_data import PropData
from client.camera import Camera
from client.renderer import Renderer
from client.event_manager import Event, EventManager, EventType, EventKeys
from client.player.controller import PlayerController
from client.player.player import Player
from client.props.prop import Prop
from client.props.prop_manager import PropManager
from client.game_map import GameMap
from common.map_data import MapData


TILESET_PATH = Path(__file__).resolve().parent / "assets" / "tileset" / "tileset.png"

class GameWorld:
    def __init__(self, player_name: str = "Player"):
        self.map = None     # built when the server sends the map
        self.player = Player(
            randint(100, 1180),
            randint(100, 620),
            player_name,
        )
        self.players: dict[str, Player] = {}
        self.controller = PlayerController(self.player)
        self.prop_manager = PropManager(interaction_range=70)
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.KEYDOWN, self.handle_keydown)
        self.event_manager.register_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
        self.props = self.prop_manager.props

        self.renderer = Renderer.get_instance()
        self.camera = Camera(self.renderer.display.size, self.player.position, 2)
        self.camera_follow_speed = 8.0
        self.renderer.attach_camera(self.camera)

    def get_nearest_prop(self) -> Prop | None:
        return self.prop_manager.find_nearest(self.player.position)

    def handle_keydown(self, event: Event) -> bool:
        if EventManager.get_instance().keyboard_captured:
            return False

        if event.get("key") == EventKeys.E:
            self.toggle_morph()
            return True

        return False

    def toggle_morph(self) -> None:
        if self.player.morphed:
            self.player.toggle_morph()
            return

        prop = self.get_nearest_prop()
        if prop is not None:
            self.player.toggle_morph(prop)

    def update(self, dt: float) -> None:
        self.controller.update()
        self.player.update(dt)
        for player in self.players.values():
            player.update(dt)
        self.prop_manager.update(dt)
        self.update_camera(dt)

    def update_camera(self, dt: float) -> None:
        smoothing = 1 - math.exp(-self.camera_follow_speed * dt)
        self.camera.follow(self.player.position, smoothing)

    def handle_message_event(self, event: Event) -> bool:
        message = event.get("message")
        if message is None:
            return False
        return self.handle_message(message)

    def handle_message(self, message: Message) -> bool:
        if message.message_type is MessageType.MAP_LOAD:
            map_data = MapData.from_bytes(message.cols, message.rows, message.tiles)
            self.map = GameMap(map_data, TILESET_PATH)
            props = [PropData(x, y, type_id) for x, y, type_id in message.props]
            self.prop_manager.load_props(props)
            return True

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = {
                name: self.players.get(name, Player(name=name))
                for name, ready in message.players
                if name != self.player.name
            }
            return True

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            if name == self.player.name:
                self.apply_server_state(self.player, message, local=True)
            else:
                player = self.players.setdefault(name, Player(name=name))
                self.apply_server_state(player, message, local=False)
            return True

        return False

    @staticmethod
    def apply_server_state(player: Player, message: Message, local: bool) -> None:
        """Correct a player with the server's authoritative state.

        The local player keeps its own input (move direction) and morph, since the
        client owns those and the server's copy may be one update behind.
        """
        player.position = pygame.Vector2(*message.position)
        player.current_speed = message.speed
        if not local:
            player.move_dir = message.move_dir
            player.morph_type = message.morph_type

    def draw(self, local_player_name: str) -> None:
        if self.map is not None:
            self.map.draw()
        self.prop_manager.draw()

        for name, player in self.players.items():
            if name != local_player_name:
                player.draw()

        self.player.draw()

    def close(self) -> None:
        if self.renderer.camera is self.camera:
            self.renderer.detach_camera()
        self.event_manager.unregister_handler(EventType.KEYDOWN, self.handle_keydown)
        self.event_manager.unregister_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
