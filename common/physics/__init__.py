"""Shared 2D top-down physics, used by both the server and the clients."""
from common.physics import materials
from common.physics.body import BodyKind, RigidBody
from common.physics.broadphase import SpatialHash
from common.physics.collider import Collider, Layer
from common.physics.collision import Contact, box_box, circle_box, circle_circle, collide
from common.physics.shapes import Bounds, Box, Circle, Shape
from common.physics.world import PhysicsServer, PhysicsWorld

__all__ = [
    "BodyKind", "Bounds", "Box", "Circle", "Collider", "Contact", "Layer", "PhysicsServer",
    "PhysicsWorld", "RigidBody", "Shape", "SpatialHash",
    "box_box", "circle_box", "circle_circle", "collide", "materials",
]
