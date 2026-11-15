import socket
import selectors
import logging

from common.protocol import MessageType, Protocol, RegisterResponseCode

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
        self.players = {}
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.socket.bind((self.host, self.port))
        self.socket.listen(1)
        self.socket.setblocking(False)
        self.selector.register(self.socket, selectors.EVENT_READ, self.accept)

        logging.debug("Server ready")

    def run(self):
        """Loop indefinetely."""
        while True:
            events = self.selector.select()
            for key, mask in events:
                callback = key.data
                callback(key.fileobj, mask)

    def accept(self, sock : socket.socket, mask):
        '''Called when the server accepts a socket.'''
        conn, addr = sock.accept()
        conn.setblocking(False)

        logging.debug(f'{addr} connected.')
        self.selector.register(conn, selectors.EVENT_READ, self.read)

    def read(self, conn : socket.socket, mask):
        '''Called when a socket has sent a message to the server.'''
        try:
            message = Protocol.receive_message(conn)
        except (ConnectionError, ValueError, BlockingIOError) as error:
            logging.debug(f"Invalid message from {conn.getpeername()}: {error}")
            self.removeConn(conn)
            return

        self.handle_message(conn, message)

    def handle_message(self, conn: socket.socket, message) -> None:
        '''Handle a validated protocol message.'''
        if message.message_type is MessageType.REGISTER:
            request_id, name = message.data
            name = name.rstrip(bytes(1))
            logging.debug(f"Register request from {name!r}")

            if name in self.players.values():
                response_code = RegisterResponseCode.DUPLICATE_USERNAME
            else:
                self.players[conn] = name
                response_code = RegisterResponseCode.OK

            Protocol.send_message(conn, Protocol.register_response(request_id, response_code))
            if response_code == RegisterResponseCode.OK:
                self.send_player_list()
            return

        logging.debug(f"Unhandled message type: {message.message_type.name}")

    def send_player_list(self) -> None:
        player_list = list(self.players.values())
        message = Protocol.player_list_update(player_list)
        for conn in self.players:
            Protocol.send_message(conn, message)

    def removeConn(self, conn : socket.socket):
        '''Remove the connection from the server.'''
        logging.debug(f"Closing {conn.getpeername()}")
        removed_player = self.players.pop(conn, None)
        self.selector.unregister(conn)

        conn.close()
        if removed_player is not None:
            self.send_player_list()
