from enum import IntEnum
from struct import Struct
from typing import NamedTuple

class MessageType(IntEnum):
    UNKNOWN = 0
    REGISTER = 1
    REGISTER_RESPONSE = 2
    PLAYER_INPUT = 3
    PLAYER_LIST_UPDATE = 4
    HEARTBEAT = 5
    LEAVE_GAME = 6
    READY_STATE = 7
    PLAYER_ROLE_ASSIGN = 8
    MAP_LOAD = 9
    MAP_LOAD_RESPONSE = 10
    WORLD_STATE = 11
    SPAWN_BULLET = 12
    TIMER_UPDATE = 13
    ROUND_RESULT = 14

PROTOCOL_VERSION = 1 # First byte of every message; peers drop messages with another version

HEADER_STRUCT = Struct("<BB") # Server -> client: protocol version, message type
CLIENT_HEADER_STRUCT = Struct("<BB16s") # Client -> server: protocol version, message type, player name

ARRAY_LENGTH_STRUCT = Struct("<H") # Number of elements before every array
PLAYER_NAME_STRUCT = Struct("<16s")
PLAYER_READY_STRUCT = Struct("<16s?") # Player list element: name, ready
PLAYER_ROLE_STRUCT = Struct("<16sB") # Role assign element: name, role
MAP_LOAD_PREFIX_STRUCT = Struct("<HHH") # Map load fields before the tiles: request id, columns, rows
PLAYER_INPUT_STRUCT = Struct("<IbbHf") # Input sequence number, move direction, morph prop type (0 = not morphed), aim angle
# Map load prop element: x, y (center), prop type. A prop's entity id is its index in the array.
PROP_DATA_STRUCT = Struct("<ddH")
WORLD_STATE_PREFIX_STRUCT = Struct("<II") # Physics tick, last input sequence number the server applied for the receiver
# World state player element: name, x, y, vx, vy, speed, move direction, morph prop type, hp, aim angle
PLAYER_STATE_STRUCT = Struct("<16sddddfbbHBf")
PROP_STATE_STRUCT = Struct("<Hdddd") # World state prop element: entity id, x, y, vx, vy
# World state bullet element: bullet id, shooter (index in the players array), shooter's shot number, x, y, vx, vy
BULLET_STATE_STRUCT = Struct("<HBHffff")
SPAWN_BULLET_STRUCT = Struct("<Hf") # Shot number, aim angle (radians)
NO_SHOOTER = 0xFF  # bullet state shooter index when the shooter left the game

def encode_player_name(name) -> bytes:
    """Encode a player name into a fixed size, NUL padded byte string."""
    if isinstance(name, str):
        name = name.encode("utf-8")
    if not isinstance(name, bytes):
        raise TypeError("player names must be str or bytes")
    return name[:PLAYER_NAME_STRUCT.size].ljust(PLAYER_NAME_STRUCT.size, bytes(1))


def header_struct_for(has_sender: bool) -> Struct:
    return CLIENT_HEADER_STRUCT if has_sender else HEADER_STRUCT


def pack_header(message_type, sender=None) -> bytes:
    """Pack a message header. With a sender, the header includes the player's name."""
    if sender is None:
        return HEADER_STRUCT.pack(PROTOCOL_VERSION, message_type)
    return CLIENT_HEADER_STRUCT.pack(PROTOCOL_VERSION, message_type, encode_player_name(sender))

def pack_array(element_struct: Struct, elements) -> bytes:
    """Encode an array: element count (ARRAY_LENGTH_STRUCT) followed by each element.

    Each element is a tuple of the values in `element_struct`.
    """
    elements = list(elements)
    if len(elements) > 0xFFFF:
        raise ValueError("too many elements in array")
    return ARRAY_LENGTH_STRUCT.pack(len(elements)) + b"".join(
        element_struct.pack(*element) for element in elements
    )


def check_protocol_version(version: int) -> None:
    """Raise if a message was encoded with another protocol version."""
    if version != PROTOCOL_VERSION:
        raise ValueError(f"unsupported protocol version: {version} (expected {PROTOCOL_VERSION})")


class Message:
    """Base class for messages.

    Each subclass sets `TYPE`, its fixed payload layout `DATA_STRUCT` (None for
    payloads with arrays) and which side sends it, and is then registered in
    `MESSAGE_CLASSES` so the receiver can find it by type.
    """

    TYPE: MessageType = MessageType.UNKNOWN
    DATA_STRUCT: Struct | None = None
    FROM_CLIENT = False  # sent by clients (header carries the player name)
    FROM_SERVER = False  # sent by the server (plain header)

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.TYPE in MESSAGE_CLASSES:
            raise TypeError(f"two message classes for {cls.TYPE.name}")
        MESSAGE_CLASSES[cls.TYPE] = cls

    def __init__(self, data: bytes, has_sender: bool = False):
        """`data` is the packed header and payload."""
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")

        header_struct = header_struct_for(has_sender)
        if self.DATA_STRUCT is not None:
            expected_size = header_struct.size + self.DATA_STRUCT.size
            if len(data) != expected_size:
                raise ValueError(
                    f"invalid message size: expected {expected_size} bytes, got {len(data)}"
                )

        if has_sender:
            version, header, sender = header_struct.unpack_from(data, 0)
            self.sender = sender.rstrip(bytes(1))
        else:
            version, header = header_struct.unpack_from(data, 0)
            self.sender = None
        check_protocol_version(version)
        self.message_type = MessageType(header)
        self.payload = data[header_struct.size:]
        self.data = self.DATA_STRUCT.unpack(self.payload) if self.DATA_STRUCT is not None else None

    @classmethod
    def decode(cls, connection, sender):
        """Read the payload from `connection` and build the message.

        The default reads `DATA_STRUCT` and passes its fields to the constructor
        in order, plus `sender` for client messages. Messages with arrays override it.
        """
        fields = cls.unpack(connection, cls.DATA_STRUCT)
        if sender is None:
            return cls(*fields)
        return cls(*fields, sender=sender)

    @staticmethod
    def read(connection, size: int) -> bytes:
        """Read exactly `size` bytes from `connection`."""
        data = bytearray()
        while len(data) < size:
            chunk = connection.receive(size - len(data))
            if not chunk:
                raise ConnectionError("connection closed before receiving a message")
            data.extend(chunk)
        return bytes(data)

    @staticmethod
    def unpack(connection, struct: Struct) -> tuple:
        """Read and decode one fixed size struct."""
        return struct.unpack(Message.read(connection, struct.size))

    @staticmethod
    def read_array(connection, element_struct: Struct) -> list[tuple]:
        """Read an array encoded by `pack_array`: element count, then the elements."""
        (count,) = Message.unpack(connection, ARRAY_LENGTH_STRUCT)
        return list(element_struct.iter_unpack(Message.read(connection, count * element_struct.size)))

    def pack(self) -> bytes:
        """Encode the header and payload into bytes."""
        return pack_header(self.message_type, self.sender) + self.payload

    def print(self) -> None:
        """Decode and print the message contents."""
        print(
            f"Message(type={self.message_type.name}, sender={self.sender}, data={self.data})"
        )


MESSAGE_CLASSES: dict[MessageType, type[Message]] = {}  # filled by Message.__init_subclass__


class RegisterResponseCode(IntEnum):
    OK = 0
    DUPLICATE_USERNAME = 1

class RegisterMessage(Message):
    """Message sent by the client to register."""

    TYPE = MessageType.REGISTER
    DATA_STRUCT = Struct("<")  # Player name travels in the client header
    FROM_CLIENT = True

    def __init__(self, sender):
        data = pack_header(self.TYPE, sender) + self.DATA_STRUCT.pack()
        super().__init__(data, has_sender=True)


class RegisterResponse(Message):
    """Answer to RegisterMessage."""

    TYPE = MessageType.REGISTER_RESPONSE
    DATA_STRUCT = Struct("<HB")  # request id, RegisterResponseCode
    FROM_SERVER = True

    def __init__(self, request_id, response_code):
        data = pack_header(self.TYPE) + self.DATA_STRUCT.pack(request_id, response_code)
        super().__init__(data)

        self.request_id = request_id
        self.response_code = response_code


class PlayerRole(IntEnum):
    HIDER = 0
    SEEKER = 1

class GamePhase(IntEnum):
    WAITING_ROOM = 0
    PREGAME = 1
    GAMEPLAY = 2

class PlayerRoleAssignMessage(Message):
    """Message sent by the server to assign roles to all players."""

    TYPE = MessageType.PLAYER_ROLE_ASSIGN
    FROM_SERVER = True

    def __init__(self, roles):
        encoded_roles = [
            (encode_player_name(name), PlayerRole(role).value) for name, role in roles
        ]
        data = pack_header(self.TYPE) + pack_array(PLAYER_ROLE_STRUCT, encoded_roles)
        super().__init__(data)
        self.roles = {
            name.rstrip(bytes(1)).decode("utf-8", errors="replace"): PlayerRole(role)
            for name, role in encoded_roles
        }

    @classmethod
    def decode(cls, connection, sender):
        return cls(cls.read_array(connection, PLAYER_ROLE_STRUCT))


class ReadyStateMessage(Message):
    """Message sent by a client to set its ready status."""

    TYPE = MessageType.READY_STATE
    DATA_STRUCT = Struct("<?")
    FROM_CLIENT = True

    def __init__(self, ready: bool, sender):
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")

        data = pack_header(self.TYPE, sender) + self.DATA_STRUCT.pack(ready)
        super().__init__(data, has_sender=True)
        self.ready = ready

class PlayerListUpdateMessage(Message):
    """Message sent by the server to update the list of players."""

    TYPE = MessageType.PLAYER_LIST_UPDATE
    FROM_SERVER = True

    def __init__(self, players):
        encoded_players = []
        for player in players:
            if isinstance(player, tuple):
                name, ready = player
            else:
                name, ready = player, False
            encoded_players.append((encode_player_name(name), bool(ready)))

        data = pack_header(self.TYPE) + pack_array(PLAYER_READY_STRUCT, encoded_players)
        super().__init__(data)
        self.players = [
            (name.rstrip(bytes(1)).decode("utf-8", errors="replace"), ready)
            for name, ready in encoded_players
        ]

    @classmethod
    def decode(cls, connection, sender):
        return cls(cls.read_array(connection, PLAYER_READY_STRUCT))

class PlayerInputMessage(Message):
    """Message sent by a client every frame with its input.

    `input_seq` grows by one per message, so the server can drop inputs that
    arrive out of order and tell the client which input it applied last.
    """

    TYPE = MessageType.PLAYER_INPUT
    DATA_STRUCT = PLAYER_INPUT_STRUCT
    FROM_CLIENT = True

    def __init__(self, input_seq, move_x, move_y, morph_type, aim_angle, sender):
        data = pack_header(self.TYPE, sender) + self.DATA_STRUCT.pack(
            input_seq, move_x, move_y, morph_type, aim_angle
        )
        super().__init__(data, has_sender=True)

        self.input_seq = input_seq
        self.move_dir = (move_x, move_y)
        self.morph_type = morph_type
        self.aim_angle = aim_angle  # radians, see PlayerData.aim_angle


class SpawnBulletMessage(Message):
    """Message sent by a client when its player shoots.

    The server spawns the bullet at its own position of the shooter, along
    `aim_angle` (the client's aim when it clicked). `shot_seq` is copied into
    the bullet's world state so the client can match it with its local bullet.
    """

    TYPE = MessageType.SPAWN_BULLET
    DATA_STRUCT = SPAWN_BULLET_STRUCT
    FROM_CLIENT = True

    def __init__(self, shot_seq, aim_angle, sender):
        data = pack_header(self.TYPE, sender) + self.DATA_STRUCT.pack(shot_seq, aim_angle)
        super().__init__(data, has_sender=True)

        self.shot_seq = shot_seq
        self.aim_angle = aim_angle  # radians, see PlayerData.aim_angle


class PlayerState(NamedTuple):
    """One player in a WorldStateMessage."""

    name: str
    x: float
    y: float
    vx: float
    vy: float
    speed: float
    move_x: int
    move_y: int
    morph_type: int
    hp: int
    aim_angle: float


class PropState(NamedTuple):
    """One prop in a WorldStateMessage. `entity_id` is the prop's index in the map load."""

    entity_id: int
    x: float
    y: float
    vx: float
    vy: float


class BulletState(NamedTuple):
    """One bullet in a WorldStateMessage. `shooter` is the shooter's index in the
    message's players array (NO_SHOOTER if they left)."""

    bullet_id: int
    shooter: int
    shot_seq: int
    x: float
    y: float
    vx: float
    vy: float


class WorldStateMessage(Message):
    """Message sent by the server to each client every tick: every player, prop and bullet.

    Layout: WORLD_STATE_PREFIX_STRUCT (tick, last input sequence number applied
    for the receiving client), then the players array (PLAYER_STATE_STRUCT
    elements), the props array (PROP_STATE_STRUCT elements) and the bullets
    array (BULLET_STATE_STRUCT elements).
    """

    TYPE = MessageType.WORLD_STATE
    FROM_SERVER = True

    def __init__(self, tick, last_input_seq, players, props, bullets=()):
        """`players`: (name, x, y, vx, vy, speed, move_x, move_y, morph_type, hp, aim_angle) tuples.
        `props`: (entity_id, x, y, vx, vy) tuples.
        `bullets`: (bullet_id, shooter index in `players`, shot_seq, x, y, vx, vy) tuples."""
        encoded_players = [
            (encode_player_name(name), *rest) for name, *rest in players
        ]
        data = (
            pack_header(self.TYPE)
            + WORLD_STATE_PREFIX_STRUCT.pack(tick, last_input_seq)
            + pack_array(PLAYER_STATE_STRUCT, encoded_players)
            + pack_array(PROP_STATE_STRUCT, props)
            + pack_array(BULLET_STATE_STRUCT, bullets)
        )
        super().__init__(data)
        self.tick = tick
        self.last_input_seq = last_input_seq
        self.players = [
            PlayerState(name.rstrip(bytes(1)).decode("utf-8", errors="replace"), *rest)
            for name, *rest in encoded_players
        ]
        self.props = [PropState(*prop) for prop in props]
        self.bullets = [BulletState(*bullet) for bullet in bullets]

    @classmethod
    def decode(cls, connection, sender):
        tick, last_input_seq = cls.unpack(connection, WORLD_STATE_PREFIX_STRUCT)
        players = cls.read_array(connection, PLAYER_STATE_STRUCT)
        props = cls.read_array(connection, PROP_STATE_STRUCT)
        bullets = cls.read_array(connection, BULLET_STATE_STRUCT)
        return cls(tick, last_input_seq, players, props, bullets)

class TimerUpdateMessage(Message):
    """Message sent by the server with the phase of the game and the seconds left in it.
    It is sent when the phase changes and then once per second, so a lost message fixes itself."""

    TYPE = MessageType.TIMER_UPDATE
    DATA_STRUCT = Struct("<Bf")  # game phase, seconds left in it
    FROM_SERVER = True

    def __init__(self, phase, seconds_left):
        data = pack_header(self.TYPE) + self.DATA_STRUCT.pack(phase, seconds_left)
        super().__init__(data)
        self.phase = GamePhase(phase)
        self.seconds_left = seconds_left

class RoundResultMessage(Message):
    """Message sent by the server with the role that won the round."""

    TYPE = MessageType.ROUND_RESULT
    DATA_STRUCT = Struct("<B")  # winning player role
    FROM_SERVER = True

    def __init__(self, winning_role):
        data = pack_header(self.TYPE) + self.DATA_STRUCT.pack(winning_role)
        super().__init__(data)
        self.winning_role = PlayerRole(winning_role)

class HeartbeatMessage(Message):
    """Message used to check that the other endpoint is still available.

    Sent in both directions: with the client header when a client sends it,
    with the plain header when the server answers.
    """

    TYPE = MessageType.HEARTBEAT
    DATA_STRUCT = Struct("<")
    FROM_CLIENT = True
    FROM_SERVER = True

    def __init__(self, sender=None):
        """`sender` is set when a client sends it, None when the server answers."""
        data = pack_header(self.TYPE, sender)
        super().__init__(data, has_sender=sender is not None)


class MapLoadMessage(Message):
    """Message sent by the server with the tile grid of the map, one byte per tile, and the complete prop list.

    Layout: MAP_LOAD_PREFIX_STRUCT (request id, columns, rows), then columns * rows
    tile bytes, then the props array (PROP_DATA_STRUCT elements).
    """

    TYPE = MessageType.MAP_LOAD
    FROM_SERVER = True
    MAX_SIZE = 60000  # must fit in one UDP datagram

    def __init__(self, cols, rows, tiles: bytes, props, request_id=1):
        if not isinstance(tiles, bytes):
            raise TypeError("tiles must be bytes")
        if cols <= 0 or rows <= 0 or cols > 0xFFFF or rows > 0xFFFF:
            raise ValueError("invalid map size")
        # one byte per tile, so the grid length must match the map size
        if len(tiles) != cols * rows:
            raise ValueError("tile data does not match the map size")

        encoded_props = []
        for prop in props:
            if hasattr(prop, "x"):
                encoded_props.append((prop.x, prop.y, int(prop.type_id)))
            else:
                x, y, type_id = prop
                encoded_props.append((x, y, int(type_id)))

        data = (
            pack_header(self.TYPE)
            + MAP_LOAD_PREFIX_STRUCT.pack(request_id, cols, rows)
            + tiles
            + pack_array(PROP_DATA_STRUCT, encoded_props)
        )
        if len(data) > self.MAX_SIZE:
            raise ValueError("map too large for one datagram")
        super().__init__(data)
        self.request_id = request_id
        self.cols = cols
        self.rows = rows
        self.tiles = tiles
        self.props = encoded_props

    @classmethod
    def decode(cls, connection, sender):
        request_id, cols, rows = cls.unpack(connection, MAP_LOAD_PREFIX_STRUCT)
        tiles = cls.read(connection, cols * rows)
        props = cls.read_array(connection, PROP_DATA_STRUCT)
        return cls(cols, rows, tiles, props, request_id)


class MapLoadResponse(Message):
    """Acknowledgement sent by a client after loading a map."""

    TYPE = MessageType.MAP_LOAD_RESPONSE
    DATA_STRUCT = Struct("<H")  # request id
    FROM_CLIENT = True

    def __init__(self, request_id, sender):
        if not isinstance(request_id, int):
            raise TypeError("request_id must be int")

        data = pack_header(self.TYPE, sender) + self.DATA_STRUCT.pack(request_id)
        super().__init__(data, has_sender=True)
        self.request_id = request_id


class LeaveGameMessage(Message):
    """Message sent by a client when leaving the game."""

    TYPE = MessageType.LEAVE_GAME
    DATA_STRUCT = Struct("<")
    FROM_CLIENT = True

    def __init__(self, sender):
        data = pack_header(self.TYPE, sender)
        super().__init__(data, has_sender=True)
