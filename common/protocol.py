from enum import IntEnum
from struct import Struct

HEADER_STRUCT = Struct("<B")

class MessageType(IntEnum):
    UNKNOWN = 0
    REGISTER = 1
    REGISTER_RESPONSE = 2
    PLAYER_STATE_UPDATE = 3


class RegisterResponseCode(IntEnum):
    OK = 0
    DUPLICATE_USERNAME = 1


DATA_STRUCTS = {
    MessageType.REGISTER: Struct("<H16s"),
    MessageType.REGISTER_RESPONSE: Struct("<HB"),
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
    """Message sent by the server to assign a role (hider or seeker) to a player."""

class PlayerListUpdateMessage(Message):
    """Message sent by the server to update the list of players."""

class PlayerStateUpdateMessage(Message):
    """Message sent by the client or server to update the state of a set of players."""


class Protocol:
    """Helpers for creating and sending protocol messages."""

    @staticmethod
    def register(name: bytes, request_id: int) -> RegisterMessage:
        return RegisterMessage(name, request_id)

    @staticmethod
    def register_response(request_id: int, response_code: int) -> RegisterResponse:
        return RegisterResponse(request_id, response_code)

    @staticmethod
    def send_message(connection, message: Message) -> None:
        if not isinstance(message, Message):
            raise TypeError("message must be a Message")

        connection.sendall(message.pack())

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
        if data_struct is None:
            raise ValueError(f"unsupported message type: {message_type.name}")

        payload = Protocol._receive_exact(connection, data_struct.size)
        return Message(header + payload, data_struct)

    @staticmethod
    def _receive_exact(connection, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            chunk = connection.recv(size - len(data))
            if not chunk:
                raise ConnectionError("connection closed before receiving a message")
            data.extend(chunk)
        return bytes(data)