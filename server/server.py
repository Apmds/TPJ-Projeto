import socket
import selectors
import logging
import time
import random

from common.protocol import Connection, Protocol
from common.messages import MessageType, RegisterResponseCode, PlayerRole
from common.player_data import PlayerData
from common.prop_data import PropData
from common.prop_types import PROP_TYPES, PropTypeId

logging.basicConfig(
    level=logging.DEBUG,
    handlers=[
        logging.FileHandler("server.log"),
        logging.StreamHandler(),
    ]
)

class Server:
    def __init__(self):
        self.host = ''
        self.port = 50007

        self.selector = selectors.DefaultSelector()
        self.players: dict[Connection, PlayerData] = {}
        self.connections: dict[tuple[str, int], Connection] = {}
        self.last_activity: dict[Connection, float] = {}
        self.client_timeout = 5.0
        self.map_request_id = 1
        self.props = [
            PropData(random.randint(40, 1240), random.randint(40, 680), random.choice(list(PROP_TYPES)))
            for _ in range(12)
        ]
        self.connection = Connection(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self.connection.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.connection.sock.bind((self.host, self.port))
        self.connection.setblocking(False)
        self.selector.register(self.connection.sock, selectors.EVENT_READ, self.read)

        logging.debug("Server ready")

    def run(self):
        """Loop indefinetely."""
        while True:
            events = self.selector.select(timeout=1.0)
            for key, mask in events:
                callback = key.data
                callback(key.fileobj, mask)
            self.remove_timed_out_clients()

    def accept(self, sock : socket.socket, mask):
        '''Called when the server accepts a socket.'''
        conn, addr = sock.accept()
        conn.setblocking(False)

        logging.debug(f'{addr} connected.')
        self.selector.register(conn, selectors.EVENT_READ, self.read)

    def read(self, sock: socket, mask):
        '''Called when a socket has sent a message to the server.'''
        try:
            message = Protocol.receive_message(self.connection, from_client=True)
            conn = self.connections.setdefault(
                self.connection.address,
                Connection(sock, self.connection.address),
            )
            self.last_activity[conn] = time.monotonic()
        except (ConnectionError, ValueError, BlockingIOError) as error:
            try:
                peer = self.connection.address or "unknown client"
            except OSError:
                peer = "disconnected client"
            logging.debug(f"Invalid message from {peer}: {error}")
            return

        if message is None:
            return

        try:
            self.handle_message(conn, message)
        except Exception:
            logging.exception(
                f"Error handling {message.message_type.name} from {conn.address}"
            )

    def handle_message(self, conn: Connection, message) -> None:
        '''Handle a validated protocol message.'''
        if message.message_type is MessageType.REGISTER:
            name = message.sender
            logging.debug(f"Register request from {name!r}")

            if name in self.get_player_names():
                response_code = RegisterResponseCode.DUPLICATE_USERNAME
            else:
                self.players[conn] = self.create_default_player_data(name)
                response_code = RegisterResponseCode.OK

            Protocol.send_message(conn, Protocol.register_response(0, response_code))
            if response_code == RegisterResponseCode.OK:
                self.send_player_list()
            return

        if not self.verify_sender(conn, message):
            return

        if message.message_type is MessageType.HEARTBEAT:
            Protocol.send_message(conn, Protocol.heartbeat())
            return

        if message.message_type is MessageType.MAP_LOAD_RESPONSE:
            if message.request_id == self.map_request_id:
                logging.debug(f"Map load acknowledged by {conn.address}")
            return

        if message.message_type is MessageType.LEAVE_GAME:
            self.removeConn(conn)
            return

        if message.message_type is MessageType.READY_STATE:
            player = self.players.get(conn)
            if player is not None:
                player.ready = message.ready
                self.send_player_list()
                if player.ready:
                    self.assign_roles_if_ready()
            return

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            if message.morph_type != PropTypeId.NONE and message.morph_type not in PROP_TYPES:
                logging.warning(f"Invalid morph type {message.morph_type} from {conn.address}")
                return
            data = PlayerData.fromPlayerStateUpdateMessage(message)
            data.ready = self.players[conn].ready
            self.players[conn] = data
            self.update_players_state(conn, data)
            return

        logging.debug(f"Unhandled message type: {message.message_type.name}")

    def verify_sender(self, conn: Connection, message) -> bool:
        '''Check that the name in the message header matches the player registered on the connection.'''
        player = self.players.get(conn)
        server_name = player.name if player is not None else None
        if server_name is None or server_name != message.sender:
            logging.warning(
                f"Ids of the message of type {message.message_type.name} from {conn.address} "
                f"don't match (server has {server_name!r}; client has {message.sender!r})"
            )
            return False
        return True

    def get_player_names(self) -> list[str]:
        ret = []
        for data in self.players.values():
            ret.append(data.name)
        return ret

    def create_default_player_data(self, name) -> PlayerData:
        return PlayerData(name, 0, 0)

    def update_players_state(self, sender: Connection, player: PlayerData):
        """Broadcast a player's latest state to every other registered client."""
        message = player.asPlayerStateUpdateMessage()
        for conn in self.players:
            if conn is not sender:
                Protocol.send_message(conn, message)

    def send_player_list(self) -> None:
        """Sends the player names and ready statuses to all players."""

        player_list = [(player.name, player.ready) for player in self.players.values()]
        message = Protocol.player_list_update(player_list)
        for conn in self.players:
            Protocol.send_message(conn, message)

    def assign_roles_if_ready(self) -> None:
        if not self.players or not all(player.ready for player in self.players.values()):
            return

        sockets = list(self.players)
        seeker_index = random.randrange(len(sockets))
        roles = []
        for index, conn in enumerate(sockets):
            role = PlayerRole.SEEKER if index == seeker_index else PlayerRole.HIDER
            roles.append((self.players[conn].name, role))

        message = Protocol.player_role_assign(roles)
        for conn in sockets:
            Protocol.send_message(conn, message)
            Protocol.send_message(conn, Protocol.map_load(self.props, self.map_request_id))

    def removeConn(self, conn: Connection):
        '''Remove the connection from the server.'''
        try:
            peer = conn.address
        except OSError:
            peer = "disconnected client"
        logging.debug(f"Closing {peer}")
        removed_player = self.players.pop(conn, None)
        self.last_activity.pop(conn, None)
        self.connections.pop(conn.address, None)
        if removed_player is not None:
            self.send_player_list()

    def remove_timed_out_clients(self) -> None:
        deadline = time.monotonic() - self.client_timeout
        for conn, last_activity in list(self.last_activity.items()):
            if last_activity < deadline:
                self.removeConn(conn)
