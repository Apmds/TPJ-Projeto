from enum import IntEnum
import struct

HEADER_STRUCT = struct.Struct("<B")

class MessageType(IntEnum):
    UNKNOWN = 0


class Message:
    """Base class for messages."""

    def __init__(self, data: bytes, data_struct: struct.Struct):
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        if not isinstance(data_struct, struct.Struct):
            raise TypeError("data_struct must be a struct.Struct")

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


