import logging
from socket import SOCK_STREAM, socket
from struct import error as StructError

from common.net.messages import (
    HEADER_STRUCT,
    MESSAGE_CLASSES,
    PLAYER_NAME_STRUCT,
    Message,
    MessageType,
    check_protocol_version,
)


class Protocol:
    """Sends and receives messages."""

    @staticmethod
    def send_message(connection, message: Message) -> None:
        if not isinstance(message, Message):
            raise TypeError("message must be a Message")

        connection.send(message.pack())

    @staticmethod
    def receive_message(connection, from_client: bool = False) -> Message | None:
        """Receive one message.

        `from_client` must be True on the server (messages come from clients and
        carry the sender's name in the header) and False on the client.

        Returns None if the message is invalid (unknown type, wrong direction,
        bad size or contents): it is logged and dropped instead of raising, so a
        peer cannot crash the receiver by sending garbage. Raises BlockingIOError
        when there is nothing to read and ConnectionError when a TCP peer closes.
        """
        connection.begin_message()
        try:
            message = Protocol._parse_message(connection, from_client)
            leftover = connection.unread_size()
            if leftover:
                raise ValueError(f"{leftover} unexpected bytes after the {message.message_type.name} message")
            return message
        except (ValueError, TypeError, StructError) as error:
            logging.warning(f"Dropped invalid message from {connection.address}: {error}")
            return None

    @staticmethod
    def _parse_message(connection, from_client: bool) -> Message:
        version, message_type_value = Message.unpack(connection, HEADER_STRUCT)
        check_protocol_version(version)

        try:
            message_class = MESSAGE_CLASSES[MessageType(message_type_value)]
        except (ValueError, KeyError) as error:
            raise ValueError(f"unsupported message type: {message_type_value}") from error

        # only messages from clients carry the sender's name
        sender = None
        if from_client:
            (name,) = Message.unpack(connection, PLAYER_NAME_STRUCT)
            sender = name.rstrip(bytes(1))

        if from_client and not message_class.FROM_CLIENT:
            raise ValueError(f"client sent server-only message: {message_class.TYPE.name}")
        if not from_client and not message_class.FROM_SERVER:
            raise ValueError(f"server sent client-only message: {message_class.TYPE.name}")

        return message_class.decode(connection, sender)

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

    def begin_message(self) -> None:
        """Prepare to read a new message.

        For UDP, one datagram holds exactly one message: this loads the next
        datagram and discards anything left over from the previous one, so a
        malformed datagram can never bleed into the next message. Raises
        BlockingIOError if no datagram is waiting on a non-blocking socket.
        """
        if self.is_tcp:
            return

        self._pending.clear()
        data, address = self.sock.recvfrom(65535)
        self.address = address
        self._pending.extend(data)

    def receive(self, size: int) -> bytes:
        if size <= 0:
            return b""

        if self._pending:
            data = bytes(self._pending[:size])
            del self._pending[:size]
            return data

        if self.is_tcp:
            return self.sock.recv(size)

        raise ValueError("datagram ended before the message was complete")

    def unread_size(self) -> int:
        """Bytes of the current UDP datagram not read yet (always 0 for TCP)."""
        return len(self._pending)

    def setblocking(self, flag: bool) -> None:
        self.sock.setblocking(flag)

    def close(self) -> None:
        self.sock.close()

    