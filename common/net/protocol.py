import logging
from socket import SOCK_STREAM, socket
from struct import Struct, error as StructError

from common.net.messages import (
    ARRAY_LENGTH_STRUCT,
    BULLET_STATE_STRUCT,
    CLIENT_MESSAGE_TYPES,
    DATA_STRUCTS,
    HEADER_STRUCT,
    MAP_LOAD_PREFIX_STRUCT,
    PLAYER_NAME_STRUCT,
    PLAYER_READY_STRUCT,
    PLAYER_ROLE_STRUCT,
    PLAYER_STATE_STRUCT,
    PROP_DATA_STRUCT,
    PROP_STATE_STRUCT,
    WORLD_STATE_PREFIX_STRUCT,
    HeartbeatMessage,
    LeaveGameMessage,
    MapLoadMessage,
    MapLoadResponse,
    Message,
    MessageType,
    PlayerListUpdateMessage,
    PlayerInputMessage,
    PlayerRoleAssignMessage,
    ReadyStateMessage,
    RegisterMessage,
    RegisterResponse,
    RoundResultMessage,
    SERVER_MESSAGE_TYPES,
    SpawnBulletMessage,
    WorldStateMessage,
    array_size,
    check_protocol_version,
    has_named_header,
    TimerUpdateMessage,
)

class Protocol:
    """Helpers for creating and sending protocol messages."""

    @staticmethod
    def register(name: bytes) -> RegisterMessage:
        return RegisterMessage(name)

    @staticmethod
    def register_response(request_id: int, response_code: int) -> RegisterResponse:
        return RegisterResponse(request_id, response_code)

    @staticmethod
    def player_list_update(players) -> PlayerListUpdateMessage:
        return PlayerListUpdateMessage(players)

    @staticmethod
    def ready_state(ready: bool, sender: bytes) -> ReadyStateMessage:
        return ReadyStateMessage(ready, sender)

    @staticmethod
    def player_role_assign(roles) -> PlayerRoleAssignMessage:
        return PlayerRoleAssignMessage(roles)

    @staticmethod
    def player_input(input_seq, move_x, move_y, morph_type, aim_angle, sender) -> PlayerInputMessage:
        return PlayerInputMessage(input_seq, move_x, move_y, morph_type, aim_angle, sender)

    @staticmethod
    def world_state(tick, last_input_seq, players, props, bullets=()) -> WorldStateMessage:
        """`players`: (name, x, y, vx, vy, speed, move_x, move_y, morph_type, hp, aim_angle) tuples.
        `props`: (entity_id, x, y, vx, vy) tuples.
        `bullets`: (bullet_id, shooter index in `players`, shot_seq, x, y, vx, vy) tuples."""
        return WorldStateMessage(tick, last_input_seq, players, props, bullets)

    @staticmethod
    def spawn_bullet(shot_seq, aim_angle, sender) -> SpawnBulletMessage:
        return SpawnBulletMessage(shot_seq, aim_angle, sender)

    @staticmethod
    def heartbeat(sender=None) -> HeartbeatMessage:
        return HeartbeatMessage(sender)

    @staticmethod
    def leave_game(sender: bytes) -> LeaveGameMessage:
        return LeaveGameMessage(sender)

    @staticmethod
    def map_load(cols, rows, tiles: bytes, props, request_id=1) -> MapLoadMessage:
        return MapLoadMessage(cols, rows, tiles, props, request_id)

    @staticmethod
    def map_load_response(request_id, sender: bytes) -> MapLoadResponse:
        return MapLoadResponse(request_id, sender)

    @staticmethod
    def timer_update(phase, seconds_left) -> TimerUpdateMessage:
        return TimerUpdateMessage(phase, seconds_left)

    @staticmethod
    def round_result(winning_role) -> RoundResultMessage:
        return RoundResultMessage(winning_role)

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
        header = Protocol._receive_exact(connection, HEADER_STRUCT.size)
        version, message_type_value = HEADER_STRUCT.unpack(header)
        check_protocol_version(version)

        try:
            message_type = MessageType(message_type_value)
        except ValueError as error:
            raise ValueError(
                f"unsupported message type: {message_type_value}"
            ) from error

        sender = None
        if has_named_header(message_type, from_client):
            name = Protocol._receive_exact(connection, PLAYER_NAME_STRUCT.size)
            header += name
            sender = PLAYER_NAME_STRUCT.unpack(name)[0].rstrip(bytes(1))

        if from_client and message_type in SERVER_MESSAGE_TYPES:
            raise ValueError(f"client sent server-only message: {message_type.name}")
        if not from_client and message_type in CLIENT_MESSAGE_TYPES:
            raise ValueError(f"server sent client-only message: {message_type.name}")

        data_struct = DATA_STRUCTS.get(message_type)
        if message_type is MessageType.PLAYER_LIST_UPDATE:
            array = Protocol._receive_array(connection, PLAYER_READY_STRUCT)
            return PlayerListUpdateMessage.from_bytes(header + array)

        if message_type is MessageType.PLAYER_ROLE_ASSIGN:
            array = Protocol._receive_array(connection, PLAYER_ROLE_STRUCT)
            return PlayerRoleAssignMessage.from_bytes(header + array)

        if message_type is MessageType.MAP_LOAD:
            prefix = Protocol._receive_exact(connection, MAP_LOAD_PREFIX_STRUCT.size)
            _, cols, rows = MAP_LOAD_PREFIX_STRUCT.unpack(prefix)
            tiles = Protocol._receive_exact(connection, cols * rows)
            array = Protocol._receive_array(connection, PROP_DATA_STRUCT)
            return MapLoadMessage.from_bytes(header + prefix + tiles + array)

        if message_type is MessageType.WORLD_STATE:
            prefix = Protocol._receive_exact(connection, WORLD_STATE_PREFIX_STRUCT.size)
            players = Protocol._receive_array(connection, PLAYER_STATE_STRUCT)
            props = Protocol._receive_array(connection, PROP_STATE_STRUCT)
            bullets = Protocol._receive_array(connection, BULLET_STATE_STRUCT)
            return WorldStateMessage.from_bytes(header + prefix + players + props + bullets)

        if data_struct is None:
            raise ValueError(f"unsupported message type: {message_type.name}")

        payload = Protocol._receive_exact(connection, data_struct.size)
        if message_type is MessageType.REGISTER:
            return RegisterMessage(sender)
        if message_type is MessageType.READY_STATE:
            (ready,) = data_struct.unpack(payload)
            return ReadyStateMessage(ready, sender)
        if message_type is MessageType.MAP_LOAD_RESPONSE:
            (request_id,) = data_struct.unpack(payload)
            return MapLoadResponse(request_id, sender)
        if message_type is MessageType.PLAYER_INPUT:
            input_seq, move_x, move_y, morph_type, aim_angle = data_struct.unpack(payload)
            return PlayerInputMessage(input_seq, move_x, move_y, morph_type, aim_angle, sender)
        if message_type is MessageType.SPAWN_BULLET:
            shot_seq, aim_angle = data_struct.unpack(payload)
            return SpawnBulletMessage(shot_seq, aim_angle, sender)
        if message_type is MessageType.HEARTBEAT:
            return HeartbeatMessage(sender)
        if message_type is MessageType.LEAVE_GAME:
            return LeaveGameMessage(sender)
        if message_type is MessageType.TIMER_UPDATE:
            phase, seconds_left = data_struct.unpack(payload)
            return TimerUpdateMessage(phase, seconds_left)
        if message_type is MessageType.ROUND_RESULT:
            (winning_role,) = data_struct.unpack(payload)
            return RoundResultMessage(winning_role)
        return Message(header + payload, data_struct, sender is not None)

    @staticmethod
    def _receive_array(connection, element_struct: Struct) -> bytes:
        """Receive the raw bytes of an array (element count + elements), to decode with `unpack_array`."""
        count_data = Protocol._receive_exact(connection, ARRAY_LENGTH_STRUCT.size)
        (count,) = ARRAY_LENGTH_STRUCT.unpack(count_data)
        return count_data + Protocol._receive_exact(connection, array_size(element_struct, count))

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

    