import json
import random

from PIL import Image

from common.map.map_metadata import MetadataError, split
from common.game.prop_types import PropTypeId
from common.map.zones import ZoneType

TILE = 32           # game units per tile

# colors used in the map image for walls, ground and background
WALL = (0, 0, 0)
GROUND = (128, 128, 128)
BACKGROUND = (255, 255, 255)
COLOR_KINDS = {WALL: "wall", GROUND: "ground", BACKGROUND: "background"}

# the position of each kind in this tuple is the number sent over the network
TILE_KINDS = ("background", "ground", "wall")


def parse_zones(data: bytes) -> dict[str, ZoneType]:
    """The zone types in the data stored in a map image (see map_metadata).

    The data is UTF-8 JSON like:
        {"zones": [{"name": "bedroom", "color": [255, 255, 0],
                    "props": {"CHEST": 1, "CHAIR": [0, 2]}}]}
    A prop quantity is a fixed count or a [minimum, maximum] range.
    Raises MetadataError when anything is wrong with it.
    """
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MetadataError(f"map data is not valid JSON: {error}") from error
    if not isinstance(payload, dict):
        raise MetadataError("map data must be a JSON object")
    zone_list = payload.get("zones", [])
    if not isinstance(zone_list, list):
        raise MetadataError("'zones' must be a list")

    zones = {}
    colors = dict(COLOR_KINDS)  # color -> what already uses it
    for index, entry in enumerate(zone_list):
        zone = _parse_zone(index, entry)
        if zone.name in zones:
            raise MetadataError(f"two zones are named '{zone.name}'")
        if zone.color in colors:
            raise MetadataError(f"zone '{zone.name}' has the same color as {colors[zone.color]}")
        zones[zone.name] = zone
        colors[zone.color] = f"zone '{zone.name}'"
    return zones


def _parse_zone(index: int, entry) -> ZoneType:
    if not isinstance(entry, dict):
        raise MetadataError(f"zone {index} must be a JSON object")
    name = entry.get("name")
    if not isinstance(name, str) or not name:
        raise MetadataError(f"zone {index} needs a name")

    color = entry.get("color")
    if not (isinstance(color, list) and len(color) == 3 and all(_is_int(v) and 0 <= v <= 255 for v in color)):
        raise MetadataError(f"zone '{name}': color must be [r, g, b] with values from 0 to 255")

    props = entry.get("props", {})
    if not isinstance(props, dict):
        raise MetadataError(f"zone '{name}': props must be a JSON object")
    quantities = {}
    for prop_name, quantity in props.items():
        if prop_name not in PropTypeId.__members__ or prop_name == PropTypeId.NONE.name:
            raise MetadataError(f"zone '{name}': unknown prop '{prop_name}'")
        quantities[PropTypeId[prop_name]] = _parse_quantity(name, prop_name, quantity)
    return ZoneType(name, tuple(color), quantities)


def _parse_quantity(zone_name: str, prop_name: str, quantity) -> int | tuple[int, int]:
    if _is_int(quantity) and quantity >= 0:
        return quantity
    if (isinstance(quantity, list) and len(quantity) == 2 and all(_is_int(v) for v in quantity)
            and 0 <= quantity[0] <= quantity[1]):
        return tuple(quantity)
    raise MetadataError(
        f"zone '{zone_name}': quantity of '{prop_name}' must be a count or "
        f"[minimum, maximum], not negative, got {quantity!r}"
    )


def _is_int(value) -> bool:
    # JSON true/false load as bools, which Python counts as ints
    return isinstance(value, int) and not isinstance(value, bool)


class MapData:
    """The map as a grid of tile kinds. It needs no window or tileset.
    The server builds it from the map image, the clients from the server's message."""

    def __init__(self, tiles, zones=None, zone_types=None):
        self.tiles = tiles
        self.rows = len(tiles)
        self.cols = len(tiles[0])
        # size of the whole map in game units
        self.width, self.height = self.cols * TILE, self.rows * TILE

        # zone name of every tile, or None when there is no zone 
        # only the server fills this in
        self.zones = zones or [[None] * self.cols for _ in range(self.rows)]
        # the zone types defined in the map image, by name (only the server has them)
        self.zone_types: dict[str, ZoneType] = zone_types or {}
        # the tiles of each zone, so a random tile of a zone is quick to find
        self._zone_tiles = {}
        for r, row in enumerate(self.zones):
            for c, name in enumerate(row):
                if name is not None:
                    self._zone_tiles.setdefault(name, []).append((r, c))

    @classmethod
    def from_image(cls, image_path):
        """Loads the map directly from an image. Used by the server only, one pixel is one tile.
        The zone types come from the data below the map (see map_metadata)."""
        # RGB drops any alpha channel and turns palette images into plain colors
        with Image.open(image_path) as image:
            image, data = split(image)
        if data is None:
            print(f"[map] {image_path} has no zone data, the map has no zones")
            zone_types = {}
        else:
            zone_types = parse_zones(data)
        # every zone has its own color in the map image
        zone_colors = {zone.color: name for name, zone in zone_types.items()}
        cols, rows = image.size
        pixels = image.load()
        tiles = []
        zones = []
        for r in range(rows):
            row = []
            zone_row = []
            for c in range(cols):
                color = pixels[c, r]
                if color in zone_colors:
                    # a zone tile is ground with a zone name
                    row.append("ground")
                    zone_row.append(zone_colors[color])
                else:
                    # unknown colors are reported and treated as background
                    if color not in COLOR_KINDS:
                        print(f"[map] unknown color {color} at tile ({c}, {r})")
                    row.append(COLOR_KINDS.get(color, "background"))
                    zone_row.append(None)
            tiles.append(row)
            zones.append(zone_row)
        return cls(tiles, zones, zone_types)

    def zone_tiles(self, zone_name):
        """All the tiles painted with the color of this zone."""
        return self._zone_tiles.get(zone_name, [])

    def random_point_in_zone(self, zone_name):
        """A random point inside a random tile of the zone.
        The point is free and does not snap to the grid."""
        row, col = random.choice(self._zone_tiles[zone_name])
        return (col + random.random()) * TILE, (row + random.random()) * TILE

    def random_ground_point(self, half_width=0, half_height=None, tries=1000):
        """A random point where a box of this size around it is all on ground."""
        for _ in range(tries):
            x = random.uniform(0, self.width)
            y = random.uniform(0, self.height)
            if self.fits_on_ground(x, y, half_width, half_height):
                return x, y
        raise RuntimeError("no free ground position found on the map")

    def to_bytes(self):
        # one byte per tile, row by row
        return bytes(TILE_KINDS.index(kind) for row in self.tiles for kind in row)

    @classmethod
    def from_bytes(cls, cols, rows, data):
        """Rebuild the grid from the bytes the server sent."""
        tiles = []
        for r in range(rows):
            row = []
            for c in range(cols):
                number = data[r * cols + c]
                # a number we do not know is treated as background
                row.append(TILE_KINDS[number] if number < len(TILE_KINDS) else "background")
            tiles.append(row)
        return cls(tiles)

    def kind(self, row, col):
        # anything outside the map counts as background
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return self.tiles[row][col]
        return "background"

    def fits_on_ground(self, x, y, half_width, half_height=None):
        # every tile under the box around (x, y) must be ground
        if half_height is None:
            half_height = half_width
        for row in range(int((y - half_height) // TILE), int((y + half_height) // TILE) + 1):
            for col in range(int((x - half_width) // TILE), int((x + half_width) // TILE) + 1):
                if self.kind(row, col) != "ground":
                    return False
        return True
