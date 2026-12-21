from client.renderer.renderer import Renderer
from client.renderer.constants import Surface
from client.core.resource_loader import ImageResource, ResourceLoader
from common.map.map_data import TILE

TILESET = "tileset/tileset.png"
SHEET_TILE = 16     # pixels per tile in the tileset image (drawn at 2x)

# where each kind sits in the tileset image: (column, row)
TILE_CELLS = {"ground": (1, 1), "background": (0, 3)}

# The wall uses a 3x3 autotile: perimeter cells are edges and corners
WALL_TILE_CELLS = {
    "top_left": (0, 0),
    "top": (1, 0),
    "top_right": (2, 0),
    "left": (0, 1),
    "center": (1, 1),
    "right": (2, 1),
    "bottom_left": (0, 2),
    "bottom": (1, 2),
    "bottom_right": (2, 2),
}

# which wall piece to use based on the background tiles around it
# every neighbor tile that is background adds a number to the total
# north adds 1, east adds 2, south adds 4 and west adds 8
WALL_MASKS = {
    0: "center",         # no neighbor is background
    1: "top",            # one neighbor is background
    2: "right",
    4: "bottom",
    8: "left",
    9: "top_left",       # two neighbors are background, top and left
    3: "top_right",      # top and right
    12: "bottom_left",   # bottom and left
    6: "bottom_right",   # bottom and right
}

# if the window becomes resizable, space with no tiles will be filled with this color (water color)
FILL_COLOR = (155, 212, 195)


class GameMap:
    def __init__(self, map_data, tileset=TILESET):
        self.renderer = Renderer.get_instance()
        self.data = map_data
        self.tiles = map_data.tiles
        self.cols, self.rows = map_data.cols, map_data.rows
        self.width, self.height = map_data.width, map_data.height

        self.tile_images = self._load_tile_images(tileset)
        self.image = self._build_image()

    def _load_tile_images(self, tileset):
        sheet = ResourceLoader.get_instance().get(tileset, ImageResource).surface
        images = {}
        for kind, (col, row) in TILE_CELLS.items():
            cell = sheet.subsurface(col * SHEET_TILE, row * SHEET_TILE, SHEET_TILE, SHEET_TILE)
            images[kind] = Renderer.scale_surface(cell, (TILE, TILE))   # 16 -> 32, stays sharp
        for variant, (col, row) in WALL_TILE_CELLS.items():
            cell = sheet.subsurface(col * SHEET_TILE, row * SHEET_TILE, SHEET_TILE, SHEET_TILE)
            images[f"wall_{variant}"] = Renderer.scale_surface(cell, (TILE, TILE))
        return images

    def _is_background(self, row, col):
        # anything outside the map counts as background
        return self.data.kind(row, col) == "background"

    def _wall_variant(self, row, col):
        # what tiles to look at next to the wall (background) or considering the edge of the map as background 
        mask = (self._is_background(row - 1, col) * 1      # top
                + self._is_background(row, col + 1) * 2    # right
                + self._is_background(row + 1, col) * 4    # bottom
                + self._is_background(row, col - 1) * 8)   # left

        variant = WALL_MASKS.get(mask)
        if variant is None:
            # the tileset has no piece for this combination, so report it and use the center piece
            print(f"[map] no wall piece for neighbor mask {mask} at tile ({col}, {row})")
            return "center"
        return variant

    def _build_image(self):
        surf = Surface((self.width, self.height))
        fallback = self.tile_images["ground"]
        for r in range(self.rows):
            for c in range(self.cols):
                kind = self.tiles[r][c]
                if kind == "wall":
                    image = self.tile_images[f"wall_{self._wall_variant(r, c)}"]
                else:
                    image = self.tile_images.get(kind, fallback)
                surf.blit(image, (c * TILE, r * TILE))
        return surf.convert()

    def draw(self):
        self.renderer.display.fill(FILL_COLOR)
        self.renderer.blit(self.image, (0, 0))