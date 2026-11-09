import socket
import selectors
import logging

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
        data = conn.recv(1024)

        if data:
            print(data)
        else:   # Remove if empty data
            logging.debug(f"{conn.getpeername()} exited.")
            self.removeConn(conn)

    def removeConn(self, conn : socket.socket):
        '''Remove the connection from the server.'''
        logging.debug(f"Closing {conn.getpeername()}")
        self.selector.unregister(conn)

        conn.close()
