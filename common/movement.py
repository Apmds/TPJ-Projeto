"""Player movement shared by the client and the server.

`apply_player_drive` turns the player's input into a force on its physics body,
so collisions can stop or push it. Both sides run it with the same inputs so
the client's prediction matches the server's authoritative result.

`simulate_movement` is the older kinematic version (no collisions), still used
until the server and client run the physics world.
"""
import math

from pygame import Vector2

from common.physics.materials import DRIVE_GAIN

BASE_SPEED = 250.0
MAX_SPEED = 500.0
ACCELERATION = 100.0  # Speed increase per second while moving


def simulate_movement(data, dt: float) -> None:
    """Advance a PlayerData's speed and position by `dt` seconds using its move direction."""
    update_speed(data, dt)
    length = math.hypot(data.move_x, data.move_y)
    if length == 0:
        return
    data.x += data.move_x / length * data.speed * dt
    data.y += data.move_y / length * data.speed * dt


def update_speed(data, dt: float) -> None:
    """Speed ramp: grows while the player holds a direction, resets when idle."""
    if data.move_x == 0 and data.move_y == 0:
        data.speed = BASE_SPEED
    else:
        data.speed = min(MAX_SPEED, data.speed + ACCELERATION * dt)


def apply_player_drive(body, data, dt: float) -> None:
    """Push a player's body towards the velocity its input asks for.

    The force closes DRIVE_GAIN of the gap per second, scaled by the body's mass
    so a player morphed into a heavy prop accelerates just as fast. With no
    input the target is zero, so the same force brakes the player. Contacts
    still shove the body for a moment, and mass decides who wins a push.
    """
    update_speed(data, dt)
    direction = Vector2(data.move_x, data.move_y)
    target = direction.normalize() * data.speed if direction else Vector2()
    body.apply_force((target - body.velocity) * (body.mass * DRIVE_GAIN))
