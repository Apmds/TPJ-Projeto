import socket
import selectors
import logging
import time

from common.config import DEFAULT_PORT, SERVER_BIND_HOST
from server_states import SERVER_STATES, SERVER_TRANSITIONS
from game_state import GameState
from common.util.fsm import FSM
from common.physics.materials import PHYSICS_RATE
from common.net.protocol import Connection, Protocol

logging.basicConfig(
    level=logging.DEBUG,
    handlers=[
        logging.FileHandler("server.log"),
        logging.StreamHandler(),
    ]
)

class Server:
    def __init__(self):
        self.host = SERVER_BIND_HOST
        self.port = DEFAULT_PORT

        self.selector = selectors.DefaultSelector()
        self.connections: dict[tuple[str, int], Connection] = {}
        self.last_activity: dict[Connection, float] = {}
        self.client_timeout = 5.0
        self.tick_interval = 1 / PHYSICS_RATE  # Simulation and state broadcast rate

        self.game = GameState()
        self.fsm = FSM(SERVER_STATES, SERVER_TRANSITIONS)
        self.event = ""

        self.connection = Connection(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self.connection.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.connection.sock.bind((self.host, self.port))
        self.connection.setblocking(False)
        self.selector.register(self.connection.sock, selectors.EVENT_READ, self.read)

        logging.debug("Server ready")

    def update(self):
        '''Update the current state, firing the transition named by `event` if any.'''
        # take the event first, so an event set by the state itself (a timer) is kept for the next tick
        event, self.event = self.event, ""
        self.fsm.update(event, self)

    def run(self):
        """Loop indefinetely, handling messages as they arrive and ticking at a fixed rate."""
        next_tick = time.monotonic()
        while True:
            timeout = max(0.0, next_tick - time.monotonic())
            events = self.selector.select(timeout=timeout)
            for key, mask in events:
                callback = key.data
                callback(key.fileobj, mask)

            now = time.monotonic()
            if now < next_tick:
                continue

            self.update()
            self.remove_timed_out_clients()

            next_tick += self.tick_interval
            if next_tick < now:
                next_tick = now + self.tick_interval  # fell behind: skip ticks instead of bursting

    def read(self, sock: socket.socket, mask):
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
            event = self.fsm.current.handle_message(self, conn, message)
            if event:
                self.event = event
        except Exception:
            logging.exception(
                f"Error handling {message.message_type.name} from {conn.address}"
            )

    def remove_connection(self, conn: Connection):
        '''Remove the connection (and its player, if any) from the server.'''
        try:
            peer = conn.address
        except OSError:
            peer = "disconnected client"
        logging.debug(f"Closing {peer}")
        removed_player = self.game.remove_player(conn)
        self.last_activity.pop(conn, None)
        self.connections.pop(conn.address, None)
        if removed_player is not None:
            self.fsm.current.player_left(self, removed_player)
            self.game.send_player_list()

    def remove_timed_out_clients(self) -> None:
        deadline = time.monotonic() - self.client_timeout
        for conn, last_activity in list(self.last_activity.items()):
            if last_activity < deadline:
                self.remove_connection(conn)
