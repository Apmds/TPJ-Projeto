from dataclasses import dataclass
from enum import IntEnum


class PropTypeId(IntEnum):
    """Kinds of props. Sent over the network as an unsigned short; 0 means "no prop"."""

    NONE = 0
    BIG_TABLE = 1
    SMALL_TABLE = 2
    CHAIR = 3
    SHELF = 4
    CHEST = 5
    BLUE_BED = 6
    GREEN_BED = 7
    RED_BED = 8
    BLUE_LAMP = 9
    GREEN_LAMP = 10
    RED_LAMP = 11
    BLUE_FLOWER_POT = 12
    SUNFLOWER_POT = 13
    SMALL_PLANT_POT = 14


@dataclass(frozen=True)
class PropType:
    """Static definition shared by every prop of one kind."""

    id: PropTypeId
    size: tuple[int, int]  # visible footprint in pixels (width, height)
    mass: float = 1.0
    linear_drag: float = 6.0 # pushed props stop within about half a second
    
    # Physics box (width, height). Defaults to `size`.
    collider_size: tuple[int, int] | None = None

    def __post_init__(self) -> None:
        if self.collider_size is None:
            object.__setattr__(self, "collider_size", self.size)


def _define(*types: PropType) -> dict[PropTypeId, PropType]:
    return {prop_type.id: prop_type for prop_type in types}


PROP_TYPES: dict[PropTypeId, PropType] = _define(
    PropType(PropTypeId.BIG_TABLE, (16, 16), mass=8),
    PropType(PropTypeId.SMALL_TABLE, (16, 16), mass=4),
    PropType(PropTypeId.CHAIR, (16, 16), mass=3),
    PropType(PropTypeId.SHELF, (16, 16), mass=10),
    PropType(PropTypeId.CHEST, (16, 16), mass=6),
    PropType(PropTypeId.BLUE_BED, (16, 32), mass=10),
    PropType(PropTypeId.GREEN_BED, (16, 32), mass=10),
    PropType(PropTypeId.RED_BED, (16, 32), mass=10),
    PropType(PropTypeId.BLUE_LAMP, (16, 16), mass=1.5),
    PropType(PropTypeId.GREEN_LAMP, (16, 16), mass=1.5),
    PropType(PropTypeId.RED_LAMP, (16, 16), mass=1.5),
    PropType(PropTypeId.BLUE_FLOWER_POT, (16, 16), mass=1),
    PropType(PropTypeId.SUNFLOWER_POT, (16, 16), mass=1),
    PropType(PropTypeId.SMALL_PLANT_POT, (16, 16), mass=1),
)


def get_prop_type(type_id: int) -> PropType:
    try:
        return PROP_TYPES[PropTypeId(type_id)]
    except (ValueError, KeyError):
        raise ValueError(f"unknown prop type id: {type_id}") from None
