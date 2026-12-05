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
from common.movement import apply_player_drive
from common.physics.body import RigidBody
from common.physics.entities import make_player_body, make_prop_body
from common.physics.map_colliders import build_map_colliders
from common.physics.world import PhysicsServer, PhysicsWorld


TILESET_PATH = Path(__file__).resolve().parent / "assets" / "tileset" / "tileset.png"

class GameWorld:
    def __init__(self, player_name: str = "Player"):
        self.map = None     # built when the server sends the map
        # Local copy of the server's physics, built with the map. It predicts
        # every player and prop between server updates.
        self.physics: PhysicsServer | None = None
        self.prop_bodies: list[tuple[Prop, RigidBody]] = []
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
        if self.physics is not None:
            self.physics.update(dt)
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
            # build the map from the tile grid the server sent
            map_data = MapData.from_bytes(message.cols, message.rows, message.tiles)
            # load the props the server placed in the zones; their order in
            # the message is the server's prop list, so the index is the entity id
            props = [
                PropData(x, y, type_id, entity_id)
                for entity_id, (x, y, type_id) in enumerate(message.props)
            ]
            self.load_map(map_data, props)
            return True

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            names = {name for name, ready in message.players if name != self.player.name}
            for name in set(self.players) - names:
                self.remove_player(name)
            for name in names:
                self.get_player(name)
            return True

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            if name == self.player.name:
                self.apply_server_state(self.player, message, local=True)
            else:
                self.apply_server_state(self.get_player(name), message, local=False)
            return True

        return False

    def get_player(self, name: str) -> Player:
        """Returns the remote player called `name`, created if new."""
        player = self.players.get(name)
        if player is None:
            player = self.players[name] = Player(name=name)
            if self.physics is not None:
                self._add_player_body(player)
        return player

    def remove_player(self, name: str) -> None:
        player = self.players.pop(name, None)
        if player is not None and player.body is not None and self.physics is not None:
            self.physics.world.remove_body(player.body)
            player.body = None

    def load_map(self, map_data: MapData, props: list[PropData]) -> None:
        self.map = GameMap(map_data, TILESET_PATH)
        self.prop_manager.load_props(props)
        self.build_physics(map_data)

    def build_physics(self, map_data: MapData) -> None:
        """Bodies for the map, the players and the props, stepped every frame."""
        self.physics = PhysicsServer(PhysicsWorld())
        self.physics.pre_step.append(self._drive_players)
        self.physics.post_step.append(self._sync_bodies)
        world = self.physics.world
        for body in build_map_colliders(map_data):
            world.add_body(body)

        for player in (self.player, *self.players.values()):
            self._add_player_body(player)

        self.prop_bodies = []
        for prop in self.prop_manager.props:
            body = make_prop_body(prop.type_id, prop.pos, prop.data.entity_id, owner=prop)
            world.add_body(body)
            self.prop_bodies.append((prop, body))

    def _add_player_body(self, player: Player) -> None:
        player.body = make_player_body(player.position, owner=player)
        self.physics.world.add_body(player.body)

    def _drive_players(self, dt: float) -> None:
        # remote players are driven by the last input the server reported for them
        for player in (self.player, *self.players.values()):
            if not player.is_dead:
                apply_player_drive(player.body, player.data, dt)

    def _sync_bodies(self, dt: float) -> None:
        for player in (self.player, *self.players.values()):
            player.data.x, player.data.y = player.body.position
        for prop, body in self.prop_bodies:
            prop.pos = body.position

    @staticmethod
    def apply_server_state(player: Player, message: Message, local: bool) -> None:
        """Correct a player with the server's authoritative state (this also
        moves its body). The body keeps its velocity: the server doesn't send it.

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
