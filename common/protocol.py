from enum import IntEnum
from struct import Struct
from socket import SOCK_STREAM, socket

HEADER_STRUCT = Struct("<B")

class MessageType(IntEnum):
    UNKNOWN = 0
    REGISTER = 1
    REGISTER_RESPONSE = 2
    PLAYER_STATE_UPDATE = 3
    PLAYER_LIST_UPDATE = 4
    HEARTBEAT = 5
    LEAVE_GAME = 6
    READY_STATE = 7
    PLAYER_ROLE_ASSIGN = 8


class PlayerRole(IntEnum):
    HIDER = 0
    SEEKER = 1


class RegisterResponseCode(IntEnum):
    OK = 0
    DUPLICATE_USERNAME = 1


ARRAY_LENGTH_STRUCT = Struct("<H")
PLAYER_NAME_STRUCT = Struct("<16s")
PLAYER_DATA_STRUCT = Struct("<16sddBBB?HH") # Name, position, RGB, morphed, morph size

DATA_STRUCTS = {
    MessageType.REGISTER: Struct("<H16s"),
    MessageType.REGISTER_RESPONSE: Struct("<HB"),
    MessageType.PLAYER_STATE_UPDATE: PLAYER_DATA_STRUCT,
    MessageType.HEARTBEAT: Struct("<"),
    MessageType.LEAVE_GAME: Struct("<"),
    MessageType.READY_STATE: Struct("<?"),
}


class Message:
    """Base class for messages."""

    def __init__(self, data: bytes, data_struct: Struct):
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        if not isinstance(data_struct, Struct):
            raise TypeError("data_struct must be a Struct")

        expected_size = HEADER_STRUCT.size + data_struct.size
        if len(data) != expected_size:
            raise ValueError(
                f"invalid message size: expected {expected_size} bytes, got {len(data)}"
            )

        (header,) = HEADER_STRUCT.unpack_from(data, 0)
        self.message_type = MessageType(header)
        self.data_struct = data_struct
        self.data = data_struct.unpack(data[HEADER_STRUCT.size:])

    def pack(self) -> bytes:
        """Encode the header and payload into bytes."""
        return HEADER_STRUCT.pack(self.message_type) + self.data_struct.pack(*self.data)

    def print(self) -> None:
        """Decode and print the message contents."""
        print(f"Message(type={self.message_type.name}, data={self.data})")


class RegisterMessage(Message):
    """Message sent by the client to register."""

    def __init__(self, name, request_id):
        data_struct = DATA_STRUCTS[MessageType.REGISTER]
        data = HEADER_STRUCT.pack(MessageType.REGISTER) + data_struct.pack(request_id, name)
        super().__init__(data, data_struct)

        self.name = name
        self.request_id = request_id


class RegisterResponse(Message):
    """Answer to RegisterMessage."""

    def __init__(self, request_id, response_code):
            data_struct = DATA_STRUCTS[MessageType.REGISTER_RESPONSE]
            data = HEADER_STRUCT.pack(MessageType.REGISTER_RESPONSE) + data_struct.pack(
                request_id, response_code
            )
            super().__init__(data, data_struct)

            self.request_id = request_id
            self.response_code = response_code

class PlayerRoleAssignMessage(Message):
    """Message sent by the server to assign roles to all players."""

    def __init__(self, roles):
        if len(roles) > 0xFFFF:
            raise ValueError("too many players")

        encoded_roles = []
        for name, role in roles:
            encoded_roles.append((PlayerListUpdateMessage._encode_player_name(name), PlayerRole(role).value))

        data_struct = Struct("<H" + "16sB" * len(encoded_roles))
        data = HEADER_STRUCT.pack(MessageType.PLAYER_ROLE_ASSIGN) + data_struct.pack(
            len(encoded_roles), *(value for item in encoded_roles for value in item)
        )
        super().__init__(data, data_struct)
        self.roles = {
            name.rstrip(bytes(1)).decode("utf-8", errors="replace"): role
            for name, role in encoded_roles
        }

    @classmethod
    def from_bytes(cls, data: bytes):
        if len(data) < HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size:
            raise ValueError("invalid player role message size")

        (count,) = ARRAY_LENGTH_STRUCT.unpack_from(data, HEADER_STRUCT.size)
        expected_size = HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size + count * 17
        if len(data) != expected_size:
            raise ValueError(
                f"invalid player role message size: expected {expected_size} bytes, got {len(data)}"
            )

        offset = HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size
        roles = []
        for index in range(count):
            name_offset = offset + index * 17
            name = PLAYER_NAME_STRUCT.unpack_from(data, name_offset)[0]
            role = data[name_offset + 16]
            roles.append((name, role))
        return cls(roles)


class ReadyStateMessage(Message):
    """Message sent by a client to set its ready status."""

    def __init__(self, ready: bool):
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")

        data_struct = DATA_STRUCTS[MessageType.READY_STATE]
        data = HEADER_STRUCT.pack(MessageType.READY_STATE) + data_struct.pack(ready)
        super().__init__(data, data_struct)
        self.ready = ready

class PlayerListUpdateMessage(Message):
    """Message sent by the server to update the list of players."""


    def __init__(self, players):
        if len(players) > 0xFFFF:
            raise ValueError("too many players")

        encoded_players = []
        for player in players:
            if isinstance(player, tuple):
                name, ready = player
            else:
                name, ready = player, False
            encoded_players.append((self._encode_player_name(name), bool(ready)))

        data_struct = Struct("<H" + "16s?" * len(encoded_players))
        data = HEADER_STRUCT.pack(MessageType.PLAYER_LIST_UPDATE) + data_struct.pack(
            len(encoded_players), *(value for item in encoded_players for value in item)
        )
        super().__init__(data, data_struct)
        self.players = [
            (name.rstrip(bytes(1)).decode("utf-8", errors="replace"), ready)
            for name, ready in encoded_players
        ]

    @staticmethod
    def _encode_player_name(player) -> bytes:
        if isinstance(player, str):
            player = player.encode("utf-8")
        if not isinstance(player, bytes):
            raise TypeError("player names must be str or bytes")
        return player[:PLAYER_NAME_STRUCT.size].ljust(PLAYER_NAME_STRUCT.size, bytes(1))

    @classmethod
    def from_bytes(cls, data: bytes):
        if len(data) < HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size:
            raise ValueError("invalid player list message size")

        (count,) = ARRAY_LENGTH_STRUCT.unpack_from(data, HEADER_STRUCT.size)
        expected_size = HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size + count * 17
        if len(data) != expected_size:
            raise ValueError(
                f"invalid player list message size: expected {expected_size} bytes, got {len(data)}"
            )

        players_offset = HEADER_STRUCT.size + ARRAY_LENGTH_STRUCT.size
        players = []
        for index in range(count):
            offset = players_offset + index * 17
            name = PLAYER_NAME_STRUCT.unpack_from(data, offset)[0]
            ready = bool(data[offset + 16])
            players.append((name, ready))
        return cls(players)

class PlayerStateUpdateMessage(Message):
    """Message sent by the client or server to update the state of a set of players."""

    def __init__(self, name, x, y, r, g, b, morphed=False, morph_width=0, morph_height=0):
        data_struct = DATA_STRUCTS[MessageType.PLAYER_STATE_UPDATE]
        data = HEADER_STRUCT.pack(MessageType.PLAYER_STATE_UPDATE) + data_struct.pack(
            name, x, y, r, g, b, morphed, morph_width, morph_height
        )
        super().__init__(data, data_struct)

        self.name = name.rstrip(bytes(1)) if isinstance(name, bytes) else name
        self.position = (x, y)
        self.color = (r, g, b)
        self.morphed = morphed
        self.morph_width = morph_width
        self.morph_height = morph_height


class HeartbeatMessage(Message):
    """Message used to check that the other endpoint is still available."""

    def __init__(self):
        data_struct = DATA_STRUCTS[MessageType.HEARTBEAT]
        data = HEADER_STRUCT.pack(MessageType.HEARTBEAT)
        super().__init__(data, data_struct)


class LeaveGameMessage(Message):
    """Message sent by a client when leaving the game."""

    def __init__(self):
        data_struct = DATA_STRUCTS[MessageType.LEAVE_GAME]
        data = HEADER_STRUCT.pack(MessageType.LEAVE_GAME)
        super().__init__(data, data_struct)

class Protocol:
    """Helpers for creating and sending protocol messages."""

    @staticmethod
    def register(name: bytes, request_id: int) -> RegisterMessage:
        return RegisterMessage(name, request_id)

    @staticmethod
    def register_response(request_id: int, response_code: int) -> RegisterResponse:
        return RegisterResponse(request_id, response_code)

    @staticmethod
    def player_list_update(players) -> PlayerListUpdateMessage:
        return PlayerListUpdateMessage(players)

    @staticmethod
    def ready_state(ready: bool) -> ReadyStateMessage:
        return ReadyStateMessage(ready)

    @staticmethod
    def player_role_assign(roles) -> PlayerRoleAssignMessage:
        return PlayerRoleAssignMessage(roles)

    @staticmethod
    def player_state_update(
        name,
        x,
        y,
        r,
        g,
        b,
        morphed=False,
        morph_width=0,
        morph_height=0,
    ) -> PlayerStateUpdateMessage:
        return PlayerStateUpdateMessage(
            name, x, y, r, g, b, morphed, morph_width, morph_height
        )

    @staticmethod
    def heartbeat() -> HeartbeatMessage:
        return HeartbeatMessage()

    @staticmethod
    def leave_game() -> LeaveGameMessage:
        return LeaveGameMessage()

    @staticmethod
    def send_message(connection, message: Message) -> None:
        if not isinstance(message, Message):
            raise TypeError("message must be a Message")

        connection.send(message.pack())

    @staticmethod
    def receive_message(connection) -> Message:
        header = Protocol._receive_exact(connection, HEADER_STRUCT.size)
        (message_type_value,) = HEADER_STRUCT.unpack(header)

        try:
            message_type = MessageType(message_type_value)
        except ValueError as error:
            raise ValueError(
                f"unsupported message type: {message_type_value}"
            ) from error

        data_struct = DATA_STRUCTS.get(message_type)
        if message_type is MessageType.PLAYER_LIST_UPDATE:
            count_data = Protocol._receive_exact(connection, ARRAY_LENGTH_STRUCT.size)
            (count,) = ARRAY_LENGTH_STRUCT.unpack(count_data)
            payload = Protocol._receive_exact(connection, count * 17)
            return PlayerListUpdateMessage.from_bytes(header + count_data + payload)

        if message_type is MessageType.PLAYER_ROLE_ASSIGN:
            count_data = Protocol._receive_exact(connection, ARRAY_LENGTH_STRUCT.size)
            (count,) = ARRAY_LENGTH_STRUCT.unpack(count_data)
            payload = Protocol._receive_exact(connection, count * 17)
            return PlayerRoleAssignMessage.from_bytes(header + count_data + payload)

        if data_struct is None:
            raise ValueError(f"unsupported message type: {message_type.name}")

        payload = Protocol._receive_exact(connection, data_struct.size)
        if message_type is MessageType.READY_STATE:
            (ready,) = data_struct.unpack(payload)
            return ReadyStateMessage(ready)
        if message_type is MessageType.PLAYER_STATE_UPDATE:
            name, x, y, r, g, b, morphed, morph_width, morph_height = data_struct.unpack(payload)
            return PlayerStateUpdateMessage(
                name,
                x,
                y,
                r,
                g,
                b,
                morphed,
                morph_width,
                morph_height,
            )
        if message_type is MessageType.HEARTBEAT:
            return HeartbeatMessage()
        if message_type is MessageType.LEAVE_GAME:
            return LeaveGameMessage()
        return Message(header + payload, data_struct)

    @staticmethod
    def _receive_exact(connection, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            chunk = connection.receive(size - len(data))
            if not chunk:
                raise ConnectionError("connection closed before receiving a message")
            data.extend(chunk)
        return bytes(data)

class Connection:
    """Class that encapsulates a socket and its connection to an address."""

    def __init__(self, sock: socket, address=None):
        if not isinstance(sock, socket):
            raise TypeError("sock must be a socket")

        self.sock = sock
        self.address = address
        self._pending = bytearray()

    @property
    def is_tcp(self) -> bool:
        return self.sock.type & 0xF == SOCK_STREAM

    def send(self, data: bytes) -> None:
        if self.is_tcp:
            self.sock.sendall(data)
            return

        if self.address is None:
            raise ValueError("UDP connection has no destination address")
        self.sock.sendto(data, self.address)

    def receive(self, size: int) -> bytes:
        if size <= 0:
            return b""

        if self._pending:
            data = bytes(self._pending[:size])
            del self._pending[:size]
            return data

        if self.is_tcp:
            return self.sock.recv(size)

        data, address = self.sock.recvfrom(65535)
        self.address = address
        self._pending.extend(data)
        return self.receive(size)

    def setblocking(self, flag: bool) -> None:
        self.sock.setblocking(flag)

    def close(self) -> None:
        self.sock.close()

    