"""Bodies for the game's entities, built the same way on the server and the clients.

Players are circles. Props are boxes sized and weighted by their PropType. A
morphed player keeps the PLAYER layer but takes its prop's box, mass and drag.
"""
from common.physics import materials
from common.physics.body import RigidBody
from common.physics.collider import Collider, Layer
from common.physics.shapes import Box, Circle
from common.prop_types import PropTypeId, get_prop_type

# Players and props collide with the map and with each other.
ENTITY_MASK = Layer.MAP | Layer.PLAYER | Layer.PROP


def make_player_body(position, owner=None) -> RigidBody:
    collider = Collider(Circle(materials.PLAYER_RADIUS), Layer.PLAYER, ENTITY_MASK, owner=owner)
    return RigidBody(
        collider,
        position=position,
        mass=materials.PLAYER_MASS,
        restitution=materials.PLAYER_RESTITUTION,
        linear_drag=materials.PLAYER_DRAG,
    )


def make_prop_body(type_id: int, position, entity_id: int | None = None, owner=None) -> RigidBody:
    prop_type = get_prop_type(type_id)
    collider = Collider(Box.from_size(prop_type.collider_size), Layer.PROP, ENTITY_MASK, owner=owner)
    return RigidBody(
        collider,
        position=position,
        mass=prop_type.mass,
        restitution=materials.PROP_RESTITUTION,
        linear_drag=prop_type.linear_drag,
        entity_id=entity_id,
    )


def set_player_morph(body: RigidBody, morph_type: int) -> None:
    """Give a player's body the shape, mass and drag of `morph_type`, or the
    player's own circle for PropTypeId.NONE.

    If the new shape overlaps something, the world's positional correction
    pushes it out over the next steps.
    """
    collider = body.collider
    if morph_type == PropTypeId.NONE:
        collider.shape = Circle(materials.PLAYER_RADIUS)
        body.mass = materials.PLAYER_MASS
        body.linear_drag = materials.PLAYER_DRAG
        return

    prop_type = get_prop_type(morph_type)
    collider.shape = Box.from_size(prop_type.collider_size)
    body.mass = prop_type.mass
    body.linear_drag = prop_type.linear_drag
