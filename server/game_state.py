import math
import random
import logging
from collections import deque
from pathlib import Path
from typing import NamedTuple

from common.config import (
    BASE_SPEED,
    BULLET_DAMAGE,
    MIN_PLAYERS,
    MISS_PENALTY,
    MUZZLE_DISTANCE,
)
from common.net.protocol import Connection, Protocol
from common.game.bullet_data import BulletData
from common.game.enums import GamePhase, PlayerRole
from common.net.messages import (
    NO_SHOOTER,
    MapLoadMessage,
    Message,
    PlayerInputMessage,
    PlayerListUpdateMessage,
    PlayerRoleAssignMessage,
    SpawnBulletMessage,
    TimerUpdateMessage,
    WorldStateMessage,
)
from common.game.movement import apply_player_drive
from common.physics.body import RigidBody
from common.physics.collider import Layer
from common.physics.entities import make_bullet_body, make_player_body, make_prop_body, set_player_morph
from common.physics.map_colliders import build_map_colliders
from common.physics.materials import PLAYER_RADIUS
from common.physics.world import PhysicsServer, PhysicsWorld
from common.game.player_data import PlayerData
from common.game.prop_data import PropData
from common.game.prop_types import PROP_TYPES
from common.game.rules import can_shoot, is_frozen
from common.util.vector import Vec2
from common.map.map_data import MapData
from common.util.timer import Timer

MAP_PATH = Path(__file__).resolve().parent / "assets" / "map" / "map.png"
PROP_GAP = 4          # free space kept between props, in game units
PLACE_TRIES = 200     # attempts to find a free spot for each prop
SPAWN_TRIES = 100     # attempts to find a free spot for each player
TIMER_SEND_INTERVAL = 1.0   # seconds between timer messages to the clients
# Inputs a client can have waiting. Clients send one per frame and the server uses
# one per tick, so the queue stays short; past this the oldest are skipped, so a
# client whose inputs bunched up isn't left behind for good.
MAX_QUEUED_INPUTS = 4


def _footprint(center_x: int, center_y: int, width: int, height: int) -> tuple[int, int, int, int]:
    left = center_x - width // 2
    top = center_y - height // 2
    return left, top, left + width, top + height


def _overlaps(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class ServerBullet(NamedTuple):
    data: BulletData
    body: RigidBody
    shooter: Connection


class InputQueue:
    """A client's inputs waiting to be used, oldest first: the server uses
    exactly one per physics tick, like the client does one per frame, so its
    state after input N is the client's prediction after input N (the client
    replays its later inputs on top of it).

    Inputs older than the newest one queued (reordered or repeated datagrams)
    are dropped. Past `max_size`, the oldest are skipped.
    """

    def __init__(self, max_size: int = MAX_QUEUED_INPUTS):
        self.max_size = max_size
        self.last_seq = 0  # sequence number of the newest input queued
        self._inputs: deque[PlayerInputMessage] = deque()

    def __len__(self) -> int:
        return len(self._inputs)

    def push(self, message: PlayerInputMessage) -> None:
        if message.input_seq <= self.last_seq:
            return
        self.last_seq = message.input_seq
        self._inputs.append(message)
        while len(self._inputs) > self.max_size:
            self._inputs.popleft()

    def pop(self) -> PlayerInputMessage | None:
        """The next input to use, or None if none came in time."""
        return self._inputs.popleft() if self._inputs else None

    def clear(self) -> None:
        """Forget the waiting inputs (new round). last_seq is kept, so old
        inputs still arriving are dropped."""
        self._inputs.clear()


class GameState:
    """Shared game data (players, props) and helpers to broadcast it."""

    def __init__(self):
        self.players: dict[Connection, PlayerData] = {}
        self.input_queues: dict[Connection, InputQueue] = {}
        self.map_request_id = 1
        # the props are created at the start of every round
        self.props: list[PropData] = []

        # The physics bodies are the source of truth for positions during a
        # round; after every step they are copied into the PlayerData/PropData.
        # Player and prop bodies only exist during a round.
        self.physics = PhysicsServer(PhysicsWorld())
        self.physics.pre_step.append(self._use_queued_inputs)
        self.physics.pre_step.append(self._drive_players)
        self.physics.post_step.append(self._sync_bodies)
        self.physics.post_step.append(self._update_bullets)
        self.player_bodies: dict[Connection, RigidBody] = {}
        self.prop_bodies: list[RigidBody] = []  # index = prop entity id
        self.bullets: dict[int, ServerBullet] = {}  # by bullet id
        self.last_bullet_id = 0

        # the phase of the game and when its timer runs out, on the monotonic clock
        self.phase = GamePhase.WAITING_ROOM
        self.phase_timer = Timer()      # time left in the current phase
        self.resend_timer = Timer()     # when to tell the clients the time left again

        # the map is loaded once when the server starts
        self.load_map(MapData.from_image(MAP_PATH))

    def load_map(self, map_data: MapData) -> None:
        """Use `map_data` as the map."""
        self.map = map_data
        self.player_bodies.clear()
        self.prop_bodies = []
        for body in build_map_colliders(map_data):
            self.physics.world.add_body(body)

    def get_player_names(self) -> list[str]:
        return [player.name for player in self.players.values()]

    def add_player(self, conn: Connection, name) -> None:
        # the real spawn happens at the start of the round (spawn_players)
        self.players[conn] = PlayerData(name, 0, 0)
        self.input_queues[conn] = InputQueue()

    def remove_player(self, conn: Connection) -> PlayerData | None:
        body = self.player_bodies.pop(conn, None)
        if body is not None:
            self.physics.world.remove_body(body)
        self.input_queues.pop(conn, None)
        return self.players.pop(conn, None)

    def unready_all(self) -> None:
        for player in self.players.values():
            player.ready = False

    def all_ready(self) -> bool:
        """True when there are enough players to start and all of them are ready."""
        enough = len(self.players) >= MIN_PLAYERS
        return enough and all(player.ready for player in self.players.values())

    def broadcast(self, message: Message, exclude: Connection | None = None) -> None:
        """Send a message to every registered player, except `exclude`."""
        for conn in self.players:
            if conn is not exclude:
                Protocol.send_message(conn, message)

    def send_player_list(self) -> None:
        """Send the player names and ready statuses to all players."""
        player_list = [(player.name, player.ready) for player in self.players.values()]
        self.broadcast(PlayerListUpdateMessage(player_list))

    def queue_player_input(self, sender: Connection, message: PlayerInputMessage) -> None:
        """Keep a client's input until a tick uses it (see InputQueue)."""
        queue = self.input_queues.get(sender)
        if queue is not None:
            queue.push(message)

    def _use_queued_inputs(self, dt: float) -> None:
        """Before a step: every player takes their next input. A player whose
        input didn't come in time keeps the last one."""
        for conn, queue in self.input_queues.items():
            message = queue.pop()
            if message is not None:
                self.apply_player_input(conn, message)

    def apply_player_input(self, sender: Connection, message: PlayerInputMessage) -> None:
        """Use a client's input now (move direction, morph, aim). Inputs older than the
        last one applied (reordered datagrams) are ignored.

        A dead player's input is only acknowledged (input_seq), not applied: they
        can't move, morph or aim.
        """
        player = self.players[sender]
        if message.input_seq <= player.input_seq:
            return
        player.input_seq = message.input_seq
        if player.hp <= 0:
            return
        if is_frozen(self.phase, player):
            # the seeker waits while the hiders hide, so its movement is ignored
            player.move_x, player.move_y = 0, 0
        else:
            player.move_x, player.move_y = message.move_dir
        if math.isfinite(message.aim_angle):  # a float32 from the wire can be NaN/inf
            player.aim_angle = message.aim_angle
        if message.morph_type != player.morph_type:
            player.morph_type = message.morph_type
            body = self.player_bodies.get(sender)
            if body is not None:
                set_player_morph(body, player.morph_type)

    def spawn_bullet(self, sender: Connection, message: SpawnBulletMessage) -> None:
        """Shoot for a client: the bullet starts at the server's position of the
        shooter, at the gun's tip, flying along the client's aim. Ignored if the
        player has no body or can't shoot."""
        player = self.players[sender]
        body = self.player_bodies.get(sender)
        if body is None or not can_shoot(self.phase, player):
            return
        if not math.isfinite(message.aim_angle):  # a float32 from the wire can be NaN/inf
            return

        direction = Vec2(math.cos(message.aim_angle), math.sin(message.aim_angle))
        data = BulletData(player.name, message.shot_seq, self._next_bullet_id())
        bullet_body = make_bullet_body(body.position + direction * MUZZLE_DISTANCE, direction, owner=data)
        self.physics.world.add_body(bullet_body)
        self.bullets[data.bullet_id] = ServerBullet(data, bullet_body, sender)

    def _next_bullet_id(self) -> int:
        """A free 16 bit bullet id (they wrap around)."""
        bullet_id = self.last_bullet_id
        while True:
            bullet_id = (bullet_id + 1) & 0xFFFF
            if bullet_id not in self.bullets:
                self.last_bullet_id = bullet_id
                return bullet_id

    def remove_bullet(self, bullet_id: int) -> None:
        bullet = self.bullets.pop(bullet_id, None)
        if bullet is not None:
            self.physics.world.remove_body(bullet.body)

    def _update_bullets(self, dt: float) -> None:
        """After a physics step: a bullet that touched something, or ran out of
        lifetime, is removed. A player it hits loses BULLET_DAMAGE hp; if it hits
        a wall or a prop instead, its shooter loses MISS_PENALTY hp.

        A bullet never hits its shooter, and dead players don't stop bullets.
        A bullet touching several things in one step only hits the first.
        """
        for body, other in self.physics.world.trigger_events_for(Layer.BULLET):
            bullet = self.bullets.get(body.collider.owner.bullet_id)
            if bullet is None or not bullet.data.alive:
                continue
            if other is self.player_bodies.get(bullet.shooter):
                continue
            target = other.collider.owner if other.collider.layer & Layer.PLAYER else None
            if target is not None and target.hp <= 0:
                continue
            bullet.data.alive = False
            if target is not None:
                self.damage_player(target, BULLET_DAMAGE)
            elif other.collider.layer & (Layer.MAP | Layer.PROP):
                shooter = self.players.get(bullet.shooter)  # None if they left
                if shooter is not None:
                    self.damage_player(shooter, MISS_PENALTY)
        for bullet in self.bullets.values():
            bullet.data.step(dt)
        for bullet_id in [bullet_id for bullet_id, bullet in self.bullets.items() if not bullet.data.alive]:
            self.remove_bullet(bullet_id)

    def damage_player(self, player: PlayerData, amount: int) -> None:
        """Take `amount` hp from `player` (never below 0). Clients see it in the
        next world state; a client's player dies when its hp reaches 0."""
        player.hp = max(0, player.hp - amount)
        logging.debug(f"{player.name} hit, hp {player.hp}")
        if player.hp == 0:
            # dead: drop the last input so the drive brakes the body to a stop
            player.move_x = player.move_y = 0

    def simulate(self) -> None:
        """Advance the physics by one fixed step."""
        self.physics.step()

    def _drive_players(self, dt: float) -> None:
        for conn, body in self.player_bodies.items():
            apply_player_drive(body, self.players[conn], dt)

    def _sync_bodies(self, dt: float) -> None:
        for conn, body in self.player_bodies.items():
            self.players[conn].x, self.players[conn].y = body.position
        for prop, body in zip(self.props, self.prop_bodies):
            prop.x, prop.y = body.position

    def world_state_arrays(self) -> tuple[list[tuple], list[tuple], list[tuple]]:
        """The players, props and bullets elements of a WORLD_STATE message."""
        players = []
        player_index = {conn: index for index, conn in enumerate(self.players)}
        for conn, player in self.players.items():
            body = self.player_bodies.get(conn)
            vx, vy = body.velocity if body is not None else (0.0, 0.0)
            players.append((
                player.name, player.x, player.y, vx, vy, player.speed,
                player.move_x, player.move_y, player.morph_type, player.hp, player.aim_angle,
            ))
        props = [
            (prop.entity_id, prop.x, prop.y, body.velocity.x, body.velocity.y)
            for prop, body in zip(self.props, self.prop_bodies)
        ]
        bullets = [
            (
                bullet_id, player_index.get(bullet.shooter, NO_SHOOTER), bullet.data.shot_seq,
                bullet.body.position.x, bullet.body.position.y, bullet.body.velocity.x, bullet.body.velocity.y,
            )
            for bullet_id, bullet in self.bullets.items()
        ]
        return players, props, bullets

    def broadcast_world_state(self) -> None:
        """Send every client the whole world, with the last input applied for that client."""
        players, props, bullets = self.world_state_arrays()
        for conn, player in self.players.items():
            Protocol.send_message(
                conn, WorldStateMessage(self.physics.tick, player.input_seq, players, props, bullets)
            )

    def assign_roles(self) -> None:
        """Pick a random seeker, make everyone else a hider, and send roles to all players."""
        conns = list(self.players)
        seeker = random.choice(conns)
        for conn in conns:
            self.players[conn].role = PlayerRole.SEEKER if conn is seeker else PlayerRole.HIDER
        roles = [(self.players[conn].name, self.players[conn].role) for conn in conns]
        self.broadcast(PlayerRoleAssignMessage(roles))

    def send_map(self) -> None:
        self.broadcast(MapLoadMessage(
            self.map.cols, self.map.rows, self.map.to_bytes(), self.props, self.map_request_id
        ))

    def make_props(self) -> list[PropData]:
        props = []
        # the space taken by the props already placed, used to keep them apart
        footprints = []
        for zone in self.map.zone_types.values():
            if not self.map.zone_tiles(zone.name):
                logging.warning(f"Zone {zone.name} is not painted on the map")
                continue
            for type_id, quantity in zone.props.items():
                # a fixed number, or a random number between the minimum and the maximum
                count = quantity if isinstance(quantity, int) else random.randint(*quantity)
                placed = 0
                for _ in range(count):
                    prop = self.place_prop(zone.name, type_id, footprints)
                    if prop is not None:
                        props.append(prop)
                        placed += 1
                # not an error, the zone is just too small for all of them
                if placed < count:
                    logging.warning(
                        f"Zone {zone.name}: placed {placed} of {count} {type_id.name} (not enough room)"
                    )
            logging.debug(f"Zone {zone.name}: {len(self.map.zone_tiles(zone.name))} tiles")
        for entity_id, prop in enumerate(props):
            prop.entity_id = entity_id
        logging.debug(f"Spawned {len(props)} props")
        return props

    def place_prop(self, zone_name, type_id, footprints) -> PropData | None:
        # a random spot in the zone where the footprint is on ground and touches no other prop
        width, height = PROP_TYPES[type_id].size
        for _ in range(PLACE_TRIES):
            x, y = self.map.random_point_in_zone(zone_name)
            # the prop must not stick into a wall or the water
            if not self.map.fits_on_ground(x, y, width / 2, height / 2):
                continue
            # the box includes the gap so props never touch
            footprint = _footprint(int(x), int(y), width + PROP_GAP, height + PROP_GAP)
            if any(_overlaps(footprint, other) for other in footprints):
                continue
            footprints.append(footprint)
            return PropData(x, y, type_id)
        return None

    def new_round(self) -> None:
        # new props and a new map id for the round
        self.map_request_id = self.map_request_id % 0xFFFF + 1
        self.clear_bodies()
        self.add_props(self.make_props())
        self.spawn_players()

    def add_props(self, props: list[PropData]) -> None:
        """Use `props` as the round's props and give each one a body."""
        self.props = props
        for prop in props:
            body = make_prop_body(prop.type_id, (prop.x, prop.y), prop.entity_id, owner=prop)
            self.physics.world.add_body(body)
            self.prop_bodies.append(body)

    def spawn_players(self) -> None:
        """Give every player a body on a free ground spot (after the props are placed)."""
        for conn in self.players:
            self.spawn_player(conn)

    def spawn_player(self, conn: Connection) -> None:
        """Put the player on a random free ground spot, replacing its old body if any."""
        old_body = self.player_bodies.pop(conn, None)
        if old_body is not None:
            self.physics.world.remove_body(old_body)

        player = self.players[conn]
        player.reset_for_round()
        self.input_queues[conn].clear()  # inputs sent before the round must not be used in it
        body = make_player_body((player.x, player.y), owner=player)
        set_player_morph(body, player.morph_type)
        for _ in range(SPAWN_TRIES):
            body.position = self.map.random_ground_point(PLAYER_RADIUS)
            if not self.physics.world.overlapping(body):
                break
        else:
            logging.warning(f"No free spawn for {player.name}, it may overlap something")
        player.x, player.y = body.position
        player.speed = BASE_SPEED
        self.physics.world.add_body(body)
        self.player_bodies[conn] = body

    def clear_bodies(self) -> None:
        """Remove the player, prop and bullet bodies (the map colliders stay)."""
        for bullet_id in list(self.bullets):
            self.remove_bullet(bullet_id)
        for body in [*self.player_bodies.values(), *self.prop_bodies]:
            self.physics.world.remove_body(body)
        self.player_bodies.clear()
        self.prop_bodies = []

    def start_phase(self, phase: GamePhase, seconds: float) -> None:
        """Start the timer of a phase and tell the clients right away."""
        self.phase = phase
        self.phase_timer.start(seconds)
        self.send_timer()

    def timer_expired(self) -> bool:
        return self.phase_timer.expired

    def send_timer(self) -> None:
        self.resend_timer.start(TIMER_SEND_INTERVAL)
        self.broadcast(TimerUpdateMessage(self.phase, self.phase_timer.seconds_left))

    def update_timer(self) -> None:
        # send the time left once per second, a lost message is fixed by the next one
        if self.resend_timer.expired:
            self.send_timer()
