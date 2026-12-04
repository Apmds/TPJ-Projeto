from dataclasses import dataclass

from common.prop_types import PropTypeId


@dataclass(frozen=True)
class ZoneType:
    """A zone painted on the map. Its color in the map image marks its tiles."""

    name: str
    color: tuple[int, int, int]
    props: dict[PropTypeId, int | tuple[int, int]]  # a fixed count, or a (minimum, maximum) range picked each round


def _define(*zones: ZoneType) -> dict[str, ZoneType]:
    return {zone.name: zone for zone in zones}


# game zones, with the colors being the ones painted on the map image
# props and quantities can be changed freely
ZONES: dict[str, ZoneType] = _define(
    ZoneType("bedroom", (255, 255, 0), {
        PropTypeId.BLUE_BED: (0, 1),
        PropTypeId.RED_BED: (0, 1),
        PropTypeId.BLUE_LAMP: (1, 2),
        PropTypeId.CHEST: 1,
    }),
    ZoneType("dining", (255, 0, 255), {
        PropTypeId.BIG_TABLE: 1,
        PropTypeId.CHAIR: (2, 4),
        PropTypeId.SHELF: (0, 1),
    }),
    ZoneType("garden", (0, 255, 255), {
        PropTypeId.BLUE_FLOWER_POT: (1, 3),
        PropTypeId.SUNFLOWER_POT: (1, 3),
        PropTypeId.SMALL_PLANT_POT: (0, 2),
    }),
)

# two zones with the same color could not be told apart in the image
assert len({zone.color for zone in ZONES.values()}) == len(ZONES), "two zones share a color"