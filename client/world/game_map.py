from enum import IntEnum

from client.renderer.renderer import Renderer
from client.renderer.constants import Surface
from client.core.resource_loader import ImageResource, ResourceLoader
from common.map.map_data import TILE

TILESET = "tileset/tileset.png"
SHEET_TILE = 16     # pixels per tile in the tileset image (drawn at 2x)
WATER_CELL = (0, 4)     # (column, row) of the water tile in the tileset

# space with no tiles (if the window becomes resizable) is filled with the water color
FILL_COLOR = (155, 212, 195)


class Neighbor(IntEnum):
    """Bit a tile adds to the mask when it is not the same kind as the center tile."""
    CENTER = 1
    TOP = 2
    RIGHT = 4
    BOTTOM = 8
    LEFT = 16
    TOP_LEFT = 32       # corners only count when both sides next to them
    TOP_RIGHT = 64      # are the same kind (an inner corner)
    BOTTOM_LEFT = 128
    BOTTOM_RIGHT = 256


# the piece for each of the 47 possible masks: (column, row) in the tileset
BLOB_CELLS = {
    # row 0
    Neighbor.TOP | Neighbor.LEFT: (0, 0),
    Neighbor.TOP: (1, 0),
    Neighbor.TOP | Neighbor.RIGHT: (2, 0),
    Neighbor.TOP | Neighbor.RIGHT | Neighbor.LEFT: (3, 0),
    Neighbor.TOP | Neighbor.LEFT | Neighbor.BOTTOM_RIGHT: (4, 0),
    Neighbor.TOP | Neighbor.BOTTOM_RIGHT: (5, 0),
    Neighbor.TOP | Neighbor.BOTTOM_LEFT: (6, 0),
    Neighbor.TOP | Neighbor.RIGHT | Neighbor.BOTTOM_LEFT: (7, 0),
    Neighbor.TOP | Neighbor.BOTTOM_LEFT | Neighbor.BOTTOM_RIGHT: (8, 0),
    Neighbor.TOP_RIGHT | Neighbor.BOTTOM_LEFT: (9, 0),
    # row 1
    Neighbor.LEFT: (0, 1),
    0: (1, 1),  # every neighbor joins: plain center
    Neighbor.RIGHT: (2, 1),
    Neighbor.RIGHT | Neighbor.LEFT: (3, 1),
    Neighbor.LEFT | Neighbor.BOTTOM_RIGHT: (4, 1),
    Neighbor.BOTTOM_RIGHT: (5, 1),
    Neighbor.BOTTOM_LEFT: (6, 1),
    Neighbor.RIGHT | Neighbor.BOTTOM_LEFT: (7, 1),
    Neighbor.BOTTOM_LEFT | Neighbor.BOTTOM_RIGHT: (8, 1),
    Neighbor.TOP_LEFT | Neighbor.BOTTOM_RIGHT: (9, 1),
    # row 2
    Neighbor.BOTTOM | Neighbor.LEFT: (0, 2),
    Neighbor.BOTTOM: (1, 2),
    Neighbor.RIGHT | Neighbor.BOTTOM: (2, 2),
    Neighbor.RIGHT | Neighbor.BOTTOM | Neighbor.LEFT: (3, 2),
    Neighbor.LEFT | Neighbor.TOP_RIGHT: (4, 2),
    Neighbor.TOP_RIGHT: (5, 2),
    Neighbor.TOP_LEFT: (6, 2),
    Neighbor.RIGHT | Neighbor.TOP_LEFT: (7, 2),
    Neighbor.TOP_LEFT | Neighbor.TOP_RIGHT: (8, 2),
    Neighbor.TOP_LEFT | Neighbor.TOP_RIGHT | Neighbor.BOTTOM_LEFT: (9, 2),
    Neighbor.TOP_LEFT | Neighbor.TOP_RIGHT | Neighbor.BOTTOM_RIGHT: (10, 2),
    # row 3
    Neighbor.TOP | Neighbor.BOTTOM | Neighbor.LEFT: (0, 3),
    Neighbor.TOP | Neighbor.BOTTOM: (1, 3),
    Neighbor.TOP | Neighbor.RIGHT | Neighbor.BOTTOM: (2, 3),
    Neighbor.TOP | Neighbor.RIGHT | Neighbor.BOTTOM | Neighbor.LEFT: (3, 3),
    Neighbor.BOTTOM | Neighbor.LEFT | Neighbor.TOP_RIGHT: (4, 3),
    Neighbor.BOTTOM | Neighbor.TOP_RIGHT: (5, 3),
    Neighbor.BOTTOM | Neighbor.TOP_LEFT: (6, 3),
    Neighbor.RIGHT | Neighbor.BOTTOM | Neighbor.TOP_LEFT: (7, 3),
    Neighbor.BOTTOM | Neighbor.TOP_LEFT | Neighbor.TOP_RIGHT: (8, 3),
    Neighbor.TOP_LEFT | Neighbor.BOTTOM_LEFT | Neighbor.BOTTOM_RIGHT: (9, 3),
    Neighbor.TOP_RIGHT | Neighbor.BOTTOM_LEFT | Neighbor.BOTTOM_RIGHT: (10, 3),
    # row 4
    Neighbor.LEFT | Neighbor.TOP_RIGHT | Neighbor.BOTTOM_RIGHT: (4, 4),
    Neighbor.TOP_RIGHT | Neighbor.BOTTOM_RIGHT: (5, 4),
    Neighbor.TOP_LEFT | Neighbor.BOTTOM_LEFT: (6, 4),
    Neighbor.RIGHT | Neighbor.TOP_LEFT | Neighbor.BOTTOM_LEFT: (7, 4),
    Neighbor.TOP_LEFT | Neighbor.TOP_RIGHT | Neighbor.BOTTOM_LEFT | Neighbor.BOTTOM_RIGHT: (8, 4),
}


class GameMap:
    """The map drawn once into a single image with autotiled grass edges."""

    def __init__(self, map_data, tileset=TILESET):
        self.renderer = Renderer.get_instance()
        self.data = map_data
        self.cols, self.rows = map_data.cols, map_data.rows
        self.width, self.height = map_data.width, map_data.height

        self.water, self.pieces = self._load_tile_images(tileset)
        self.image = self._build_image()

    def _load_tile_images(self, tileset):
        sheet = ResourceLoader.get_instance().get(tileset, ImageResource).surface
        water = self._cut(sheet, *WATER_CELL)
        pieces = {mask: self._cut(sheet, col, row) for mask, (col, row) in BLOB_CELLS.items()}
        return water, pieces

    @staticmethod
    def _cut(sheet, col, row):
        cell = sheet.subsurface(col * SHEET_TILE, row * SHEET_TILE, SHEET_TILE, SHEET_TILE)
        return Renderer.scale_surface(cell, (TILE, TILE))   # 16 -> 32, stays sharp

    def _is_land(self, row, col):
        # anything outside the map counts as background
        return self.data.kind(row, col) != "background"

    def _is_wall(self, row, col):
        return self.data.kind(row, col) == "wall"

    def _mask(self, row, col, same):
        """Sum of the Neighbor bits around a tile; `same(row, col)` says which tiles join with it."""
        def other(r, c):
            return not same(r, c)

        top = other(row - 1, col)
        right = other(row, col + 1)
        bottom = other(row + 1, col)
        left = other(row, col - 1)
        mask = (other(row, col) * Neighbor.CENTER
                + top * Neighbor.TOP
                + right * Neighbor.RIGHT
                + bottom * Neighbor.BOTTOM
                + left * Neighbor.LEFT
                # a corner is ignored when a side next to it is already another kind
                + (not top and not left and other(row - 1, col - 1)) * Neighbor.TOP_LEFT
                + (not top and not right and other(row - 1, col + 1)) * Neighbor.TOP_RIGHT
                + (not bottom and not left and other(row + 1, col - 1)) * Neighbor.BOTTOM_LEFT
                + (not bottom and not right and other(row + 1, col + 1)) * Neighbor.BOTTOM_RIGHT)

        if mask not in BLOB_CELLS:
            # only happens for the center tile itself not matching, so report it and use the center piece
            print(f"[map] no piece for neighbor mask {mask} at tile ({col}, {row})")
            return 0
        return mask

    def _build_image(self):
        surf = Surface((self.width, self.height))
        for r in range(self.rows):
            for c in range(self.cols):
                pos = (c * TILE, r * TILE)
                # water under everything: the edge pieces are transparent outside the grass
                surf.blit(self.water, pos)
                # the island (ground and walls) with an edge against the water
                if self._is_land(r, c):
                    surf.blit(self.pieces[self._mask(r, c, self._is_land)], pos)
                # the walls on top, with an edge against everything that is not a wall
                if self._is_wall(r, c):
                    surf.blit(self.pieces[self._mask(r, c, self._is_wall)], pos)
        return surf.convert()

    def draw(self):
        self.renderer.display.fill(FILL_COLOR)
        self.renderer.blit(self.image, (0, 0))
