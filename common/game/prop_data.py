from common.game.prop_types import PropType, PropTypeId, get_prop_type


class PropData:
    """State of one prop on the map. (x, y) is the prop's center.

    `entity_id` server for identification over the network.
    """

    def __init__(self, x, y, type_id: int, entity_id: int | None = None):
        self.x = x
        self.y = y
        self.type_id = type_id
        self.entity_id = entity_id

    @property
    def type_id(self) -> PropTypeId:
        return self._type.id

    @type_id.setter
    def type_id(self, type_id: int) -> None:
        self._type = get_prop_type(type_id)

    @property
    def type(self) -> PropType:
        return self._type
