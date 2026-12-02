import random

import pygame

TILE = 32           # game units per tile

WALL = (0, 0, 0)
GROUND = (128, 128, 128)
BACKGROUND = (255, 255, 255)
COLOR_KINDS = {WALL: "wall", GROUND: "ground", BACKGROUND: "background"}

# the position of each kind in this tuple is the number sent over the network
TILE_KINDS = ("background", "ground", "wall")


class MapData:
    """The map as a grid of tile kinds. It needs no window or tileset.
    The server builds it from the map image, the clients from the server's message."""

    def __init__(self, tiles):
        self.tiles = tiles
        self.rows = len(tiles)
        self.cols = len(tiles[0])
        self.width, self.height = self.cols * TILE, self.rows * TILE

    @classmethod
    def from_image(cls, image_path):
        # used by the server only, one pixel is one tile
        data = pygame.image.load(image_path)
        cols, rows = data.get_size()
        tiles = []
        for r in range(rows):
            row = []
            for c in range(cols):
                color = tuple(data.get_at((c, r)))[:3]
                if color not in COLOR_KINDS:
                    print(f"[map] unknown color {color} at tile ({c}, {r})")
                row.append(COLOR_KINDS.get(color, "background"))
            tiles.append(row)
        return cls(tiles)

    def to_bytes(self):
        # one byte per tile, row by row
        return bytes(TILE_KINDS.index(kind) for row in self.tiles for kind in row)

    @classmethod
    def from_bytes(cls, cols, rows, data):
        tiles = []
        for r in range(rows):
            row = []
            for c in range(cols):
                number = data[r * cols + c]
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

    def random_ground_point(self, half_width=0, half_height=None, tries=1000):
        for _ in range(tries):
            x = random.uniform(0, self.width)
            y = random.uniform(0, self.height)
            if self.fits_on_ground(x, y, half_width, half_height):
                return x, y
        raise RuntimeError("no free ground position found on the map")