from socket import SOCK_STREAM, socket
from struct import Struct

from common.messages import (
    ARRAY_LENGTH_STRUCT,
    DATA_STRUCTS,
    PROP_DATA_STRUCT,
    HEADER_STRUCT,
    HeartbeatMessage,
    LeaveGameMessage,
    MapLoadMessage,
    MapLoadResponse,
    Message,
    MessageType,
    PlayerListUpdateMessage,
    PlayerRoleAssignMessage,
    PlayerStateUpdateMessage,
    ReadyStateMessage,
    RegisterMessage,
    RegisterResponse,
)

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
    def map_load(props, request_id=1) -> MapLoadMessage:
        return MapLoadMessage(props, request_id)

    @staticmethod
    def map_load_response(request_id) -> MapLoadResponse:
        return MapLoadResponse(request_id)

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

        if message_type is MessageType.MAP_LOAD:
            map_header = Protocol._receive_exact(connection, 4)
            (_, count) = Struct("<HH").unpack(map_header)
            props_payload = Protocol._receive_exact(
                connection,
                count * PROP_DATA_STRUCT.size,
            )
            return MapLoadMessage.from_bytes(header + map_header + props_payload)

        if data_struct is None:
            raise ValueError(f"unsupported message type: {message_type.name}")

        payload = Protocol._receive_exact(connection, data_struct.size)
        if message_type is MessageType.READY_STATE:
            (ready,) = data_struct.unpack(payload)
            return ReadyStateMessage(ready)
        if message_type is MessageType.MAP_LOAD_RESPONSE:
            (request_id,) = data_struct.unpack(payload)
            return MapLoadResponse(request_id)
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

    