import random
import logging
import pygame

from common.protocol import Connection, Protocol
from common.messages import Message, PlayerRole, PlayerStateUpdateMessage
from common.movement import simulate_movement
from common.player_data import PlayerData
from common.prop_data import PropData
from common.prop_types import PROP_TYPES
from pathlib import Path
from common.map_data import MapData
from common.zones import ZONES

MAP_PATH = Path(__file__).resolve().parent / "assets" / "map" / "map.png"
PROP_GAP = 4          # free space kept between props, in game units
PLACE_TRIES = 200     # attempts to find a free spot for each prop


class GameState:
    """Shared game data (players, props) and helpers to broadcast it."""

    def __init__(self):
        self.players: dict[Connection, PlayerData] = {}
        self.map_request_id = 1
        # the map is loaded once when the server starts
        self.map = MapData.from_image(MAP_PATH)
        # the props are created at the start of every round
        self.props = [] 

    def get_player_names(self) -> list[str]:
        return [player.name for player in self.players.values()]

    def add_player(self, conn: Connection, name) -> None:
        self.players[conn] = PlayerData(name, random.randint(100, 1180), random.randint(100, 620))

    def remove_player(self, conn: Connection) -> PlayerData | None:
        return self.players.pop(conn, None)

    def unready_all(self) -> None:
        for player in self.players.values():
            player.ready = False

    def all_ready(self) -> bool:
        return bool(self.players) and all(player.ready for player in self.players.values())

    def broadcast(self, message: Message, exclude: Connection | None = None) -> None:
        """Send a message to every registered player, except `exclude`."""
        for conn in self.players:
            if conn is not exclude:
                Protocol.send_message(conn, message)

    def send_player_list(self) -> None:
        """Send the player names and ready statuses to all players."""
        player_list = [(player.name, player.ready) for player in self.players.values()]
        self.broadcast(Protocol.player_list_update(player_list))

    def apply_player_input(self, sender: Connection, message: PlayerStateUpdateMessage) -> None:
        """Take a client's input (move direction, morph) from its state update.

        Position and speed in the message are the client's prediction and are
        ignored: the server simulates them itself in `simulate`.
        """
        player = self.players[sender]
        player.move_x, player.move_y = message.move_dir
        player.morph_type = message.morph_type

    def simulate(self, dt: float) -> None:
        """Advance every player's movement by `dt` seconds."""
        for player in self.players.values():
            simulate_movement(player, dt)

    def broadcast_player_states(self) -> None:
        """Send every player's state to every player (including their own)."""
        for player in self.players.values():
            self.broadcast(player.asPlayerStateUpdateMessage())

    def assign_roles(self) -> None:
        """Pick a random seeker, make everyone else a hider, and send roles to all players."""
        conns = list(self.players)
        seeker = random.choice(conns)
        roles = [
            (self.players[conn].name, PlayerRole.SEEKER if conn is seeker else PlayerRole.HIDER)
            for conn in conns
        ]
        self.broadcast(Protocol.player_role_assign(roles))

    def send_map(self) -> None:
        self.broadcast(Protocol.map_load(
            self.map.cols, self.map.rows, self.map.to_bytes(), self.props, self.map_request_id
        ))

    def make_props(self) -> list[PropData]:
        props = []
        # the space taken by the props already placed, used to keep them apart
        footprints = []
        for zone in ZONES.values():
            if not self.map.zone_tiles(zone.name):
                logging.warning(f"Zone {zone.name} is not painted on the map")
                continue
            for type_id, quantity in zone.props.items():
                # a fixed number, or a random number between the minimum and the maximum
                count = quantity if isinstance(quantity, int) else random.randint(*quantity)
                placed = 0
                for _ in range(count):
                    prop = self.place_prop(zone.name, type_id, footprints)
                    if prop is not None:
                        props.append(prop)
                        placed += 1
                # not an error, the zone is just too small for all of them
                if placed < count:
                    logging.warning(
                        f"Zone {zone.name}: placed {placed} of {count} {type_id.name} (not enough room)"
                    )
            logging.debug(f"Zone {zone.name}: {len(self.map.zone_tiles(zone.name))} tiles")
        logging.debug(f"Spawned {len(props)} props")
        return props

    def place_prop(self, zone_name, type_id, footprints) -> PropData | None:
        # a random spot in the zone where the footprint is on ground and touches no other prop
        width, height = PROP_TYPES[type_id].size
        for _ in range(PLACE_TRIES):
            x, y = self.map.random_point_in_zone(zone_name)
            # the prop must not stick into a wall or the water
            if not self.map.fits_on_ground(x, y, width / 2, height / 2):
                continue
            # the box includes the gap so props never touch
            box = pygame.Rect(0, 0, width + PROP_GAP, height + PROP_GAP)
            box.center = (int(x), int(y))
            if box.collidelist(footprints) != -1:
                continue
            footprints.append(box)
            return PropData(x, y, type_id)
        return None

    def new_round(self) -> None:
        # new props and a new map id for the round
        self.map_request_id = self.map_request_id % 0xFFFF + 1
        self.props = self.make_props()
