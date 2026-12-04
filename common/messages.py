from enum import IntEnum
from struct import Struct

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
    MAP_LOAD = 9
    MAP_LOAD_RESPONSE = 10

HEADER_STRUCT = Struct("<B") # Server -> client: message type
CLIENT_HEADER_STRUCT = Struct("<B16s") # Client -> server: message type, player name

ARRAY_LENGTH_STRUCT = Struct("<H")
PLAYER_NAME_STRUCT = Struct("<16s")
PLAYER_DATA_STRUCT = Struct("<ddH") # Position, morph prop type (0 = not morphed) (name in header)
PROP_DATA_STRUCT = Struct("<ddH") # x, y (center), prop type
MAP_LOAD_HEADER_STRUCT = Struct("<HHHH") # request id, columns, rows, prop count (tiles and props follow)

DATA_STRUCTS = {
    MessageType.REGISTER: Struct("<"), # Player name travels in the client header
    MessageType.REGISTER_RESPONSE: Struct("<HB"),
    MessageType.PLAYER_STATE_UPDATE: PLAYER_DATA_STRUCT,
    MessageType.HEARTBEAT: Struct("<"),
    MessageType.LEAVE_GAME: Struct("<"),
    MessageType.READY_STATE: Struct("<?"),
    MessageType.MAP_LOAD_RESPONSE: Struct("<H"),
}

# Messages only ever sent by clients (always carry the client header).
CLIENT_MESSAGE_TYPES = frozenset({
    MessageType.REGISTER,
    MessageType.READY_STATE,
    MessageType.LEAVE_GAME,
    MessageType.MAP_LOAD_RESPONSE,
})

# Messages only ever sent by the server (always carry the plain header).
SERVER_MESSAGE_TYPES = frozenset({
    MessageType.REGISTER_RESPONSE,
    MessageType.PLAYER_LIST_UPDATE,
    MessageType.PLAYER_ROLE_ASSIGN,
    MessageType.MAP_LOAD,
})

# HEARTBEAT and PLAYER_STATE_UPDATE are sent in both directions.
# HEARTBEAT: client header when sent by a client, plain header when sent by the server.
# PLAYER_STATE_UPDATE: always the named header. The name is the sender when a
# client sends it, and the player the state belongs to when the server relays it.
ALWAYS_NAMED_MESSAGE_TYPES = frozenset({
    MessageType.PLAYER_STATE_UPDATE,
})


def has_named_header(message_type, from_client: bool) -> bool:
    """Whether a message's header carries a player name."""
    return from_client or message_type in ALWAYS_NAMED_MESSAGE_TYPES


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
        return HEADER_STRUCT.pack(message_type)
    return CLIENT_HEADER_STRUCT.pack(message_type, encode_player_name(sender))

class Message:
    """Base class for messages."""

    def __init__(self, data: bytes, data_struct: Struct, has_sender: bool = False):
        if not isinstance(data, bytes):
            raise TypeError("data must be bytes")
        if not isinstance(data_struct, Struct):
            raise TypeError("data_struct must be a Struct")

        header_struct = header_struct_for(has_sender)
        expected_size = header_struct.size + data_struct.size
        if len(data) != expected_size:
            raise ValueError(
                f"invalid message size: expected {expected_size} bytes, got {len(data)}"
            )

        if has_sender:
            header, sender = header_struct.unpack_from(data, 0)
            self.sender = sender.rstrip(bytes(1))
        else:
            (header,) = header_struct.unpack_from(data, 0)
            self.sender = None
        self.message_type = MessageType(header)
        self.data_struct = data_struct
        self.data = data_struct.unpack(data[header_struct.size:])

    def pack(self) -> bytes:
        """Encode the header and payload into bytes."""
        return pack_header(self.message_type, self.sender) + self.data_struct.pack(*self.data)

    def print(self) -> None:
        """Decode and print the message contents."""
        print(
            f"Message(type={self.message_type.name}, sender={self.sender}, data={self.data})"
        )

class RegisterResponseCode(IntEnum):
    OK = 0
    DUPLICATE_USERNAME = 1

class RegisterMessage(Message):
    """Message sent by the client to register."""

    def __init__(self, sender):
        data_struct = DATA_STRUCTS[MessageType.REGISTER]
        data = pack_header(MessageType.REGISTER, sender) + data_struct.pack()
        super().__init__(data, data_struct, has_sender=True)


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


class PlayerRole(IntEnum):
    HIDER = 0
    SEEKER = 1

class PlayerRoleAssignMessage(Message):
    """Message sent by the server to assign roles to all players."""

    def __init__(self, roles):
        if len(roles) > 0xFFFF:
            raise ValueError("too many players")

        encoded_roles = []
        for name, role in roles:
            encoded_roles.append((encode_player_name(name), PlayerRole(role).value))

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

    def __init__(self, ready: bool, sender):
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")

        data_struct = DATA_STRUCTS[MessageType.READY_STATE]
        data = pack_header(MessageType.READY_STATE, sender) + data_struct.pack(ready)
        super().__init__(data, data_struct, has_sender=True)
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
        return encode_player_name(player)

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

    def __init__(
        self,
        name,
        x,
        y,
        morph_type=0,
    ):
        """`name` goes in the header: the sender when a client sends it, the
        player the state belongs to when the server relays it."""
        data_struct = DATA_STRUCTS[MessageType.PLAYER_STATE_UPDATE]
        data = pack_header(MessageType.PLAYER_STATE_UPDATE, name) + data_struct.pack(
            x, y, morph_type
        )
        super().__init__(data, data_struct, has_sender=True)

        self.name = self.sender
        self.position = (x, y)
        self.morph_type = morph_type


class HeartbeatMessage(Message):
    """Message used to check that the other endpoint is still available."""

    def __init__(self, sender=None):
        """`sender` is set when a client sends it, None when the server answers."""
        data_struct = DATA_STRUCTS[MessageType.HEARTBEAT]
        data = pack_header(MessageType.HEARTBEAT, sender)
        super().__init__(data, data_struct, has_sender=sender is not None)


class MapLoadMessage(Message):
    """Message sent by the server with the tile grid of the map, one byte per tile, and the complete prop list."""

    def __init__(self, cols, rows, tiles: bytes, props, request_id=1):
        if not isinstance(tiles, bytes):
            raise TypeError("tiles must be bytes")
        if cols <= 0 or rows <= 0 or cols > 0xFFFF or rows > 0xFFFF:
            raise ValueError("invalid map size")
        # one byte per tile, so the grid length must match the map size
        if len(tiles) != cols * rows:
            raise ValueError("tile data does not match the map size")
        if len(props) > 0xFFFF:
            raise ValueError("too many props")

        encoded_props = []
        for prop in props:
            if hasattr(prop, "x"):
                encoded_props.append((prop.x, prop.y, int(prop.type_id)))
            else:
                x, y, type_id = prop
                encoded_props.append((x, y, int(type_id)))

        # the format grows with the number of tiles and props
        data_struct = Struct(
            "<HHHH" + f"{len(tiles)}s" + PROP_DATA_STRUCT.format[1:] * len(encoded_props)
        )
        data = HEADER_STRUCT.pack(MessageType.MAP_LOAD) + data_struct.pack(
            request_id,
            cols,
            rows,
            len(encoded_props),
            tiles,
            *(value for prop in encoded_props for value in prop)
        )
        # everything has to fit in one datagram
        if len(data) > 60000:
            raise ValueError("map too large for one datagram")
        super().__init__(data, data_struct)
        self.request_id = request_id
        self.cols = cols
        self.rows = rows
        self.tiles = tiles
        self.props = encoded_props

    @classmethod
    def from_bytes(cls, data: bytes):
        meta_end = HEADER_STRUCT.size + MAP_LOAD_HEADER_STRUCT.size
        if len(data) < meta_end:
            raise ValueError("invalid map load message size")

        request_id, cols, rows, count = MAP_LOAD_HEADER_STRUCT.unpack_from(data, HEADER_STRUCT.size)
        # the tiles come first and the props come after them
        tiles_end = meta_end + cols * rows
        expected_size = tiles_end + count * PROP_DATA_STRUCT.size
        if len(data) != expected_size:
            raise ValueError(
                f"invalid map load message size: expected {expected_size} bytes, got {len(data)}"
            )

        props = [
            PROP_DATA_STRUCT.unpack_from(data, tiles_end + index * PROP_DATA_STRUCT.size)
            for index in range(count)
        ]
        return cls(cols, rows, data[meta_end:tiles_end], props, request_id)


class MapLoadResponse(Message):
    """Acknowledgement sent by a client after loading a map."""

    def __init__(self, request_id, sender):
        if not isinstance(request_id, int):
            raise TypeError("request_id must be int")

        data_struct = DATA_STRUCTS[MessageType.MAP_LOAD_RESPONSE]
        data = pack_header(MessageType.MAP_LOAD_RESPONSE, sender) + data_struct.pack(request_id)
        super().__init__(data, data_struct, has_sender=True)
        self.request_id = request_id


class LeaveGameMessage(Message):
    """Message sent by a client when leaving the game."""

    def __init__(self, sender):
        data_struct = DATA_STRUCTS[MessageType.LEAVE_GAME]
        data = pack_header(MessageType.LEAVE_GAME, sender)
        super().__init__(data, data_struct, has_sender=True)
