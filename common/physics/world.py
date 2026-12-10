import math
from collections.abc import Callable

from common.physics import materials
from common.physics.body import BodyKind, RigidBody
from common.physics.broadphase import SpatialHash
from common.physics.collider import Layer
from common.physics.collision import Contact, collide

BROADPHASE_CELL_SIZE = 64


class PhysicsWorld:
    """All the bodies, and `step(dt)` to advance them.

    Each step: integrate forces into velocities, move the bodies, find
    overlapping pairs, solve the contacts with impulses (bounce/stop), then push
    overlapping bodies apart (positional correction).

    After a step, `contacts` holds every solid overlap found in it and
    `trigger_events` every overlap that involved a trigger.
    """

    def __init__(self) -> None:
        self.bodies: list[RigidBody] = []
        self.contacts: list[Contact] = []
        self.trigger_events: list[Contact] = []
        # Static bodies never move, so they are hashed once. Moving bodies are
        # re-hashed every step.
        self._static = SpatialHash(BROADPHASE_CELL_SIZE)
        self._moving = SpatialHash(BROADPHASE_CELL_SIZE)

    def add_body(self, body: RigidBody) -> None:
        if body in self.bodies:
            raise ValueError("body is already in the world")
        self.bodies.append(body)
        if body.kind is BodyKind.STATIC:
            self._static.insert(body, body.bounds())

    def remove_body(self, body: RigidBody) -> None:
        self.bodies.remove(body)
        if body.kind is BodyKind.STATIC:
            self._rebuild_static()

    def overlapping(self, probe: RigidBody) -> list[RigidBody]:
        """Bodies in the world (other than `probe`) whose colliders overlap
        `probe`'s and that it could collide with. `probe` doesn't need to be in the world.

        Used to check a spot is free before spawning something there.
        """
        candidates = self._static.query(probe.bounds())
        candidates += [body for body in self.bodies if body.kind is not BodyKind.STATIC]
        return [
            body for body in candidates
            if body is not probe
            and probe.collider.can_collide(body.collider)
            and collide(probe, body) is not None
        ]

    def trigger_events_for(self, layer: Layer) -> list[tuple[RigidBody, RigidBody]]:
        """(body on `layer`, other body) for every trigger overlap of the last step
        that involves a body on `layer` (e.g. every bullet and what it touched)."""
        pairs = []
        for contact in self.trigger_events:
            for body, other in ((contact.a, contact.b), (contact.b, contact.a)):
                if body.collider.layer & layer:
                    pairs.append((body, other))
        return pairs

    def _rebuild_static(self) -> None:
        self._static.clear()
        for body in self.bodies:
            if body.kind is BodyKind.STATIC:
                self._static.insert(body, body.bounds())

    # ------------------------------------------------------------------- step

    def step(self, dt: float) -> None:
        moving = [body for body in self.bodies if body.kind is not BodyKind.STATIC]

        for body in moving:
            self._integrate_velocity(body, dt)
        for body in moving:
            body.position += body.velocity * dt

        self.contacts, self.trigger_events = self._find_contacts(moving)

        for _ in range(materials.SOLVER_ITERATIONS):
            for contact in self.contacts:
                self._solve_velocity(contact)
        self._correct_positions()

        for body in self.bodies:
            body.clear_forces()

    @staticmethod
    def _integrate_velocity(body: RigidBody, dt: float) -> None:
        if body.frozen:
            body.velocity = (0, 0)
            return
        if body.kind is not BodyKind.DYNAMIC:
            return  # kinematic bodies keep the velocity their code gives them

        body.velocity += body.force * (body.inv_mass * dt)
        body.velocity *= math.exp(-body.linear_drag * dt)
        speed = body.velocity.length()
        if speed > materials.MAX_SPEED_CAP:
            body.velocity.scale_to_length(materials.MAX_SPEED_CAP)

    def _find_contacts(self, moving: list[RigidBody]) -> tuple[list[Contact], list[Contact]]:
        self._moving.clear()
        for body in moving:
            self._moving.insert(body, body.bounds())

        candidates = list(self._moving.pairs())
        for body in moving:
            candidates.extend((body, other) for other in self._static.query(body.bounds()))

        contacts, triggers = [], []
        for a, b in candidates:
            if not a.collider.can_collide(b.collider):
                continue
            contact = collide(a, b)
            if contact is None:
                continue
            if a.collider.is_trigger or b.collider.is_trigger:
                triggers.append(contact)
            else:
                contacts.append(contact)
        return contacts, triggers

    @staticmethod
    def _solve_velocity(contact: Contact) -> None:
        a, b, normal = contact.a, contact.b, contact.normal
        inv_mass_sum = a.inv_mass + b.inv_mass
        if inv_mass_sum == 0:
            return

        approach = (b.velocity - a.velocity).dot(normal)
        if approach >= 0:
            return  # already separating

        restitution = min(a.restitution, b.restitution)
        impulse = normal * (-(1 + restitution) * approach / inv_mass_sum)
        a.velocity -= impulse * a.inv_mass
        b.velocity += impulse * b.inv_mass

    def _correct_positions(self) -> None:
        """Push overlapping bodies apart, deepest contact first.

        Each contact is measured again just before it is corrected, because
        earlier corrections may have moved its bodies. Without this, a body in
        an inner corner where two boxes meet gets pushed along the seam
        between them (both contacts were measured before either push) and
        sinks into the wall.
        """
        for contact in sorted(self.contacts, key=lambda contact: -contact.penetration):
            current = collide(contact.a, contact.b)
            if current is not None:
                self._correct_position(current)

    @staticmethod
    def _correct_position(contact: Contact) -> None:
        a, b = contact.a, contact.b
        inv_mass_sum = a.inv_mass + b.inv_mass
        excess = contact.penetration - materials.SLOP
        if inv_mass_sum == 0 or excess <= 0:
            return

        correction = contact.normal * (excess / inv_mass_sum * materials.CORRECTION_PERCENT)
        a.position -= correction * a.inv_mass
        b.position += correction * b.inv_mass


class PhysicsServer:
    """Runs a PhysicsWorld at a fixed rate, the same way on the server and the clients.

    The server calls `step()` once per tick. The client calls `update(frame_time)`
    every frame, which runs as many fixed steps as the elapsed time covers.

    Hooks receive the step's dt: `pre_step` runs before the world step (e.g. apply
    player drive forces), `post_step` after it (e.g. copy bodies into game data).
    """

    # Absorbs float error when the elapsed times add up to exactly one step.
    _EPSILON = 1e-9

    def __init__(self, world: PhysicsWorld, rate: int = materials.PHYSICS_RATE, max_steps: int = 5):
        if rate <= 0:
            raise ValueError("rate must be positive")
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        self.world = world
        self.rate = rate
        self.max_steps = max_steps
        self.tick = 0
        self.pre_step: list[Callable[[float], None]] = []
        self.post_step: list[Callable[[float], None]] = []
        self._accumulator = 0.0

    @property
    def dt(self) -> float:
        return 1 / self.rate

    def step(self) -> None:
        dt = self.dt
        for hook in self.pre_step:
            hook(dt)
        self.world.step(dt)
        for hook in self.post_step:
            hook(dt)
        self.tick += 1

    def update(self, elapsed: float) -> int:
        """Run the fixed steps that `elapsed` seconds cover. Returns how many ran.

        After a stall, at most `max_steps` run and the rest of the backlog is
        dropped, so the simulation slows down instead of spiralling.
        """
        if elapsed < 0:
            raise ValueError("elapsed time cannot be negative")

        self._accumulator += elapsed
        steps = 0
        while self._accumulator + self._EPSILON >= self.dt:
            if steps == self.max_steps:
                self._accumulator = 0.0
                break
            self.step()
            self._accumulator -= self.dt
            steps += 1
        return steps
