from dataclasses import dataclass

from common.game.prop_types import PropTypeId


@dataclass(frozen=True)
class ZoneType:
    """A zone painted on the map. Its color in the map image marks its tiles.
    The zones of a map are stored in the map image itself (see map_data.parse_zones)."""

    name: str
    color: tuple[int, int, int]
    props: dict[PropTypeId, int | tuple[int, int]]  # a fixed count, or a (minimum, maximum) range picked each round

