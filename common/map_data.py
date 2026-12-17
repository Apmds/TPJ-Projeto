import random

from PIL import Image

from common.zones import ZONES

TILE = 32           # game units per tile

# colors used in the map image for walls, ground and background
WALL = (0, 0, 0)
GROUND = (128, 128, 128)
BACKGROUND = (255, 255, 255)
COLOR_KINDS = {WALL: "wall", GROUND: "ground", BACKGROUND: "background"}

# every zone has its own color in the map image
ZONE_COLORS = {zone.color: name for name, zone in ZONES.items()}

# the position of each kind in this tuple is the number sent over the network
TILE_KINDS = ("background", "ground", "wall")


class MapData:
    """The map as a grid of tile kinds. It needs no window or tileset.
    The server builds it from the map image, the clients from the server's message."""

    def __init__(self, tiles, zones=None):
        self.tiles = tiles
        self.rows = len(tiles)
        self.cols = len(tiles[0])
        # size of the whole map in game units
        self.width, self.height = self.cols * TILE, self.rows * TILE

        # zone name of every tile, or None when there is no zone 
        # only the server fills this in
        self.zones = zones or [[None] * self.cols for _ in range(self.rows)]
        # the tiles of each zone, so a random tile of a zone is quick to find
        self._zone_tiles = {}
        for r, row in enumerate(self.zones):
            for c, name in enumerate(row):
                if name is not None:
                    self._zone_tiles.setdefault(name, []).append((r, c))

    @classmethod
    def from_image(cls, image_path):
        """Loads the map directly from an image. Used by the server only, one pixel is one tile."""
        # RGB drops any alpha channel and turns palette images into plain colors
        with Image.open(image_path) as image:
            image = image.convert("RGB")
        cols, rows = image.size
        pixels = image.load()
        tiles = []
        zones = []
        for r in range(rows):
            row = []
            zone_row = []
            for c in range(cols):
                color = pixels[c, r]
                if color in ZONE_COLORS:
                    # a zone tile is ground with a zone name
                    row.append("ground")        
                    zone_row.append(ZONE_COLORS[color])
                else:
                    # unknown colors are reported and treated as background
                    if color not in COLOR_KINDS:
                        print(f"[map] unknown color {color} at tile ({c}, {r})")
                    row.append(COLOR_KINDS.get(color, "background"))
                    zone_row.append(None)
            tiles.append(row)
            zones.append(zone_row)
        return cls(tiles, zones)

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
