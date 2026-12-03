"""Broad phase: cheaply find which items might overlap, before the exact
(narrow phase) tests.

The world is cut into square cells. Each item is stored in every cell its
bounds touch, and only items sharing a cell are candidates. Results keep the
insertion order, so the same inputs always give the same candidates in the
same order (the server and the clients then solve contacts the same way).
"""
import math
from collections import defaultdict

from common.physics.shapes import Bounds

Cell = tuple[int, int]


class SpatialHash:
    def __init__(self, cell_size: float = 64) -> None:
        if cell_size <= 0:
            raise ValueError("cell size must be positive")
        self.cell_size = cell_size
        self._cells: dict[Cell, list] = defaultdict(list)
        self._order: dict = {}  # item -> insertion index

    def __len__(self) -> int:
        return len(self._order)

    def clear(self) -> None:
        self._cells.clear()
        self._order.clear()

    def insert(self, item, bounds: Bounds) -> None:
        if item in self._order:
            raise ValueError("item is already in the spatial hash")
        self._order[item] = len(self._order)
        for cell in self._cells_for(bounds):
            self._cells[cell].append(item)

    def query(self, bounds: Bounds) -> list:
        """Items stored in any cell that `bounds` touches (each once)."""
        found = set()
        for cell in self._cells_for(bounds):
            found.update(self._cells.get(cell, ()))
        return sorted(found, key=self._order.__getitem__)

    def pairs(self) -> list[tuple]:
        """Every pair of items that share at least one cell (each pair once)."""
        found = set()
        for items in self._cells.values():
            for i, first in enumerate(items):
                for second in items[i + 1:]:
                    found.add((first, second))
        return sorted(found, key=lambda pair: (self._order[pair[0]], self._order[pair[1]]))

    def _cells_for(self, bounds: Bounds):
        min_x, min_y, max_x, max_y = bounds
        size = self.cell_size
        for cx in range(math.floor(min_x / size), math.floor(max_x / size) + 1):
            for cy in range(math.floor(min_y / size), math.floor(max_y / size) + 1):
                yield (cx, cy)
