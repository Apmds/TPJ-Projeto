from common.physics.materials import BULLET_LIFETIME


class BulletData:
    """State of one bullet, shared by the server and the clients. Its position
    and velocity live in its physics body.

    `shot_seq` is the shooter's shot counter: a client numbers its shots, sends
    the number with SPAWN_BULLET, and the server copies it into the world state,
    so the client can match the server's bullet with the one it spawned locally.
    `bullet_id` is given by the server; None for a client's local bullet that
    the server hasn't confirmed yet.
    """

    def __init__(self, shooter: str, shot_seq: int, bullet_id: int | None = None):
        self.shooter = shooter  # name of the player who shot it
        self.shot_seq = shot_seq
        self.bullet_id = bullet_id
        self.age = 0.0  # seconds since it was shot
        self.alive = True  # False once it hit something or ran out of lifetime

    def step(self, dt: float) -> None:
        self.age += dt
        if self.age >= BULLET_LIFETIME:
            self.alive = False
