import random

from common.protocol import Connection, Protocol
from common.messages import Message, PlayerRole, PlayerStateUpdateMessage
from common.movement import simulate_movement
from common.player_data import PlayerData
from common.prop_data import PropData
from common.prop_types import PROP_TYPES
from pathlib import Path
from common.map_data import MapData

MAP_PATH = Path(__file__).resolve().parent / "assets" / "map" / "map.png"


class GameState:
    """Shared game data (players, props) and helpers to broadcast it."""

    def __init__(self):
        self.players: dict[Connection, PlayerData] = {}
        self.map_request_id = 1
        self.map = MapData.from_image(MAP_PATH)
        self.props = [self.make_prop() for _ in range(12)]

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

    def make_prop(self) -> PropData:
        # place the prop where its whole footprint is on ground
        type_id = random.choice(list(PROP_TYPES))
        width, height = PROP_TYPES[type_id].size
        x, y = self.map.random_ground_point(width / 2, height / 2)
        return PropData(x, y, type_id)
