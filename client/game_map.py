import pygame

TILE = 32           # game units per tile
SHEET_TILE = 16     # pixels per tile in the tileset image (drawn at 2x)

WALL = (0, 0, 0)
GROUND = (128, 128, 128)
BACKGROUND = (255, 255, 255)
KINDS = {WALL: "wall", GROUND: "ground", BACKGROUND: "background"}

# where each kind sits in the tileset image: (column, row)
TILE_CELLS = {"ground": (1, 1), "wall": (1, 0), "background": (0, 3)}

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

# if the window becomes resizable, space with no tiles will be filled with this color
FILL_COLOR = (20, 20, 30)


class GameMap:
    def __init__(self, image_path, tileset_path):
        data = pygame.image.load(image_path)
        self.cols, self.rows = data.get_size()
        self.width, self.height = self.cols * TILE, self.rows * TILE

        self.tiles = []
        for r in range(self.rows):
            row = []
            for c in range(self.cols):
                color = tuple(data.get_at((c, r)))[:3]
                if color not in KINDS:
                    print(f"[map] unknown color {color} at tile ({c}, {r})")
                row.append(KINDS.get(color, "background"))
            self.tiles.append(row)

        self.tile_images = self._load_tile_images(tileset_path)
        self.image = self._build_image()

    def _load_tile_images(self, path):
        sheet = pygame.image.load(path).convert_alpha()
        images = {}
        for kind, (col, row) in TILE_CELLS.items():
            cell = sheet.subsurface(col * SHEET_TILE, row * SHEET_TILE, SHEET_TILE, SHEET_TILE)
            images[kind] = pygame.transform.scale(cell, (TILE, TILE))   # 16 -> 32, stays sharp
        for variant, (col, row) in WALL_TILE_CELLS.items():
            cell = sheet.subsurface(col * SHEET_TILE, row * SHEET_TILE, SHEET_TILE, SHEET_TILE)
            images[f"wall_{variant}"] = pygame.transform.scale(cell, (TILE, TILE))
        return images

    def _wall_variant(self, row, col):
        # what tiles to look at next to the wall (background) or considering the edge of the map as background 
        north_background = row == 0 or self.tiles[row - 1][col] == "background"
        east_background = col + 1 == self.cols or self.tiles[row][col + 1] == "background"
        south_background = row + 1 == self.rows or self.tiles[row + 1][col] == "background"
        west_background = col == 0 or self.tiles[row][col - 1] == "background"

        # Determine the wall variant based on the surrounding tiles - corners first 
        # by checking if there is contact with two background tiles at the same time
        # then edges with only one background tile 
        if north_background and west_background:
            return "top_left"
        if north_background and east_background:
            return "top_right"
        if south_background and west_background:
            return "bottom_left"
        if south_background and east_background:
            return "bottom_right"
        if north_background:
            return "top"
        if east_background:
            return "right"
        if south_background:
            return "bottom"
        if west_background:
            return "left"
        return "center"

    def _build_image(self):
        surf = pygame.Surface((self.width, self.height))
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

    def draw(self, surface):
        surface.fill(FILL_COLOR)
        surface.blit(self.image, (0, 0))