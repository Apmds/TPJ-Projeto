"""Player movement simulation shared by the client and the server.

Both sides run `simulate_movement` with the same inputs so the client's
prediction matches the server's authoritative result.
"""
import math

BASE_SPEED = 250.0
MAX_SPEED = 500.0
ACCELERATION = 100.0  # Speed increase per second while moving


def simulate_movement(data, dt: float) -> None:
    """Advance a PlayerData's speed and position by `dt` seconds using its move direction."""
    length = math.hypot(data.move_x, data.move_y)
    if length == 0:
        data.speed = BASE_SPEED
        return

    data.speed = min(MAX_SPEED, data.speed + ACCELERATION * dt)
    data.x += data.move_x / length * data.speed * dt
    data.y += data.move_y / length * data.speed * dt
