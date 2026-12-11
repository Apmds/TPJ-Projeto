"""Static colliders for the map. Built the same way on the server and the
clients from the loaded MapData, so both simulate against identical walls.

Every tile that isn't ground (walls and water) is solid. Solid tiles are merged
into a few large rectangles: fewer bodies to test, and no "ghost collisions"
where a body sliding along a wall catches on the edge between two tiles.
"""
from common.map_data import TILE, MapData
from common.physics.body import BodyKind, RigidBody
from common.physics.collider import Collider, Layer
from common.physics.shapes import Box

# Extra boxes around the map, in case something gets past the edge tiles.
BOUNDARY_THICKNESS = 4 * TILE

# (col, row, cols, rows) in tiles
TileRect = tuple[int, int, int, int]


def is_solid(map_data: MapData, row: int, col: int) -> bool:
    return map_data.kind(row, col) != "ground"


def solid_rects(map_data: MapData) -> list[TileRect]:
    """Cover every solid tile with a few large rectangles.

    1. Greedy merge into non-overlapping rectangles.
    2. Grow every rectangle as far as solid tiles allow on all four sides,
       letting it overlap others. Without this, a box can end where another
       one starts (a seam). A body pushed into the corner there is resolved
       against the seam as if it were a real face and slides into the wall.
    3. Drop rectangles that ended up inside another one.
    """
    grown = [_grow(map_data, rect) for rect in _greedy_rects(map_data)]
    rects = []
    for i, rect in enumerate(grown):
        redundant = any(
            _contains(other, rect) and (rect != other or j < i)
            for j, other in enumerate(grown)
            if j != i
        )
        if not redundant:
            rects.append(rect)
    return rects


def _grow(map_data: MapData, rect: TileRect) -> TileRect:
    col, row, cols, rows = rect

    def all_solid(tiles):
        return all(
            0 <= r < map_data.rows and 0 <= c < map_data.cols and is_solid(map_data, r, c)
            for c, r in tiles
        )

    grew = True
    while grew:
        grew = False
        if all_solid((col - 1, r) for r in range(row, row + rows)):
            col, cols, grew = col - 1, cols + 1, True
        if all_solid((col + cols, r) for r in range(row, row + rows)):
            cols, grew = cols + 1, True
        if all_solid((c, row - 1) for c in range(col, col + cols)):
            row, rows, grew = row - 1, rows + 1, True
        if all_solid((c, row + rows) for c in range(col, col + cols)):
            rows, grew = rows + 1, True
    return (col, row, cols, rows)


def _contains(outer: TileRect, inner: TileRect) -> bool:
    col, row, cols, rows = outer
    icol, irow, icols, irows = inner
    return col <= icol and row <= irow and icol + icols <= col + cols and irow + irows <= row + rows


def _greedy_rects(map_data: MapData) -> list[TileRect]:
    """Non-overlapping rectangles: scanning rows top to bottom, each unused solid
    tile starts a rectangle that extends right as far as the row allows, then
    down while the whole span of the next row is solid and unused."""
    used = [[False] * map_data.cols for _ in range(map_data.rows)]

    def free(row, col):
        return not used[row][col] and is_solid(map_data, row, col)

    rects = []
    for row in range(map_data.rows):
        for col in range(map_data.cols):
            if not free(row, col):
                continue

            cols = 1
            while col + cols < map_data.cols and free(row, col + cols):
                cols += 1

            rows = 1
            while row + rows < map_data.rows and all(
                free(row + rows, c) for c in range(col, col + cols)
            ):
                rows += 1

            for r in range(row, row + rows):
                for c in range(col, col + cols):
                    used[r][c] = True
            rects.append((col, row, cols, rows))
    return rects


def build_map_colliders(map_data: MapData) -> list[RigidBody]:
    """Static bodies for the merged solid tiles, plus a boundary around the map."""
    boxes = [
        (col * TILE, row * TILE, (col + cols) * TILE, (row + rows) * TILE)
        for col, row, cols, rows in solid_rects(map_data)
    ]

    width, height, t = map_data.width, map_data.height, BOUNDARY_THICKNESS
    boxes += [
        (-t, -t, 0, height + t),         # left, including the corners
        (width, -t, width + t, height + t),  # right, including the corners
        (0, -t, width, 0),               # top
        (0, height, width, height + t),  # bottom
    ]
    return [_static_box(*box) for box in boxes]


def _static_box(min_x, min_y, max_x, max_y) -> RigidBody:
    collider = Collider(
        Box((max_x - min_x) / 2, (max_y - min_y) / 2),
        Layer.MAP,
        Layer.PLAYER | Layer.PROP | Layer.BULLET,
    )
    center = ((min_x + max_x) / 2, (min_y + max_y) / 2)
    return RigidBody(collider, position=center, kind=BodyKind.STATIC)
