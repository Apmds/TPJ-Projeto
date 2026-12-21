import math
from collections.abc import Callable
from random import randint

from common.game.bullet_data import BulletData
from common.game.enums import GamePhase, PlayerRole
from common.net.messages import BulletState, Message, MessageType, PlayerState, PropState
from common.game.rules import is_frozen
from common.game.prop_data import PropData
from common.util.vector import Vec2
from client.renderer.camera import Camera
from client.ui.debug_overlay import DebugOverlay
from client.renderer.renderer import Renderer
from client.core.event_manager import Event, EventManager, EventType
from client.world.player.player import Player
from client.world.props.prop import Prop
from client.world.props.prop_manager import PropManager
from client.world.weapons.bullet import Bullet
from client.world.weapons.gun import Gun
from client.world.game_map import GameMap
from common.map.map_data import MapData
from common.game.movement import apply_player_drive
from common.physics.body import BodyKind, RigidBody
from common.physics.collider import Layer
from common.physics.entities import make_player_body, make_prop_body, set_player_morph
from common.physics.map_colliders import build_map_colliders
from common.physics.shapes import Circle
from common.physics.world import PhysicsServer, PhysicsWorld
from common.util.timer import Timer


# Debug overlay: collider outline colors per layer, and how far (in seconds of
# travel) the velocity line reaches.
COLLIDER_COLORS = {
    Layer.MAP: (255, 70, 70),
    Layer.PLAYER: (80, 255, 120),
    Layer.PROP: (255, 210, 60),
}
TRIGGER_COLOR = (80, 200, 255)
VELOCITY_LINE_TIME = 0.15

# How long our own bullet waits for the server's copy of it (matched by shot
# number) before it is dropped, e.g. when the SPAWN_BULLET message was lost.
PREDICTED_BULLET_TIMEOUT = 0.5

class GameWorld:
    def __init__(self, player_name: str = "Player", roles=None):
        """`roles`: every player's PlayerRole by name (from the role assign
        message); players missing from it are hiders. Seekers carry a gun."""
        self.roles = dict(roles or {})
        # the phase and the time left, sent by the server
        # the world is created when the pregame starts, so that is the first phase
        self.phase = GamePhase.PREGAME
        self.timer = Timer()
        self.winning_role: PlayerRole | None = None
        self.map = None     # built when the server sends the map
        # Local copy of the server's physics, built with the map. It predicts
        # every player and prop between server updates.
        self.physics: PhysicsServer | None = None
        self.prop_bodies: list[tuple[Prop, RigidBody]] = []  # index = prop entity id
        # latest WORLD_STATE applied: its tick, and the last input of ours the server had applied
        self.server_tick: int | None = None
        self.acked_input_seq = 0
        # Set by the GameMenu when online: forgets the inputs the server has
        # applied and returns the rest, oldest first (NetworkClient.acknowledge_inputs).
        # They are replayed on top of every world state (see reconcile_local_player).
        self.acknowledge_inputs: Callable[[int], list] | None = None
        self.player = Player(
            randint(100, 1180),
            randint(100, 620),
            player_name,
        )
        self.players: dict[str, Player] = {}
        self._apply_role(self.player)
        # Bullets the server sent, by bullet id. They stay here after dying
        # locally (hit something) until the server drops them, so a world state
        # that still has them doesn't bring them back.
        self.bullets: dict[int, Bullet] = {}
        # Our own shots not seen in a world state yet, by shot number.
        self.predicted_bullets: dict[int, Bullet] = {}
        self.prop_manager = PropManager()
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
        self.event_manager.register_handler(EventType.GUN_SHOT, self.handle_gun_shot)

        self.renderer = Renderer.get_instance()
        self.camera = Camera(self.renderer.display.size, self.player.position, 2)
        self.camera_follow_speed = 8.0
        self.renderer.attach_camera(self.camera)

        self.debug_overlay = DebugOverlay.get_instance()
        self.debug_overlay.add_world_layer("colliders", self.draw_colliders)
        self.debug_overlay.add_section("Physics", self.debug_physics_lines)
        self.debug_overlay.add_section("Players", self.debug_player_lines)

    def _apply_role(self, player: Player) -> None:
        player.data.role = self.roles.get(player.name, PlayerRole.HIDER)
        if player.role is PlayerRole.SEEKER:
            player.gun = Gun(player)

    def is_frozen(self) -> bool:
        return is_frozen(self.phase, self.player.data)
    
    def get_nearest_prop(self) -> Prop | None:
        return self.prop_manager.find_nearest(self.player.position)

    def handle_gun_shot(self, event: Event) -> bool:
        """Spawn our bullet right away; the server's copy replaces it when it
        arrives in a world state (see apply_bullet_states)."""
        if self.physics is not None and event.get("shooter") == self.player.name:
            shot_seq = event.get("shot_seq")
            self.predicted_bullets[shot_seq] = self.spawn_bullet(
                self.player.name, shot_seq, event.get("position"), event.get("direction")
            )
        return True

    def spawn_bullet(self, shooter_name: str | None, shot_seq: int, position, direction) -> Bullet:
        shooter = self.player if shooter_name == self.player.name else self.players.get(shooter_name)
        bullet = Bullet(shooter, BulletData(shooter_name, shot_seq), position, direction)
        self.physics.world.add_body(bullet.body)
        return bullet

    def all_bullets(self) -> list[Bullet]:
        return [*self.bullets.values(), *self.predicted_bullets.values()]

    def kill_bullet(self, bullet: Bullet) -> None:
        """Stop drawing and simulating a bullet (it stays tracked, see self.bullets)."""
        if bullet.alive:
            bullet.data.alive = False
        if bullet.body in self.physics.world.bodies:
            self.physics.world.remove_body(bullet.body)

    def update(self, dt: float) -> None:
        if self.physics is not None:
            self.physics.update(dt)
        self.player.update(dt)
        for player in self.players.values():
            player.update(dt)
        self.prop_manager.update(dt)
        self.update_camera(dt)

    def update_camera(self, dt: float) -> None:
        smoothing = 1 - math.exp(-self.camera_follow_speed * dt)
        self.camera.follow(self.player.draw_position, smoothing)

    def handle_message_event(self, event: Event) -> bool:
        message = event.get("message")
        if message is None:
            return False
        return self.handle_message(message)

    def handle_message(self, message: Message) -> bool:
        if message.message_type is MessageType.MAP_LOAD:
            # build the map from the tile grid the server sent
            map_data = MapData.from_bytes(message.cols, message.rows, message.tiles)
            # load the props the server placed in the zones; their order in
            # the message is the server's prop list, so the index is the entity id
            props = [
                PropData(x, y, type_id, entity_id)
                for entity_id, (x, y, type_id) in enumerate(message.props)
            ]
            self.load_map(map_data, props)
            return True

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            names = {name for name, ready in message.players if name != self.player.name}
            for name in set(self.players) - names:
                self.remove_player(name)
            for name in names:
                self.get_player(name)
            return True

        if message.message_type is MessageType.WORLD_STATE:
            self.apply_world_state(message)
            return True

        if message.message_type is MessageType.TIMER_UPDATE:
            self.phase = message.phase
            self.timer.start(message.seconds_left)
            return True

        if message.message_type is MessageType.ROUND_RESULT:
            self.winning_role = message.winning_role
            return True

        return False

    def get_player(self, name: str) -> Player:
        """Returns the remote player called `name`, created if new."""
        player = self.players.get(name)
        if player is None:
            player = self.players[name] = Player(name=name)
            self._apply_role(player)
            if self.physics is not None:
                self._add_player_body(player)
        return player

    def remove_player(self, name: str) -> None:
        player = self.players.pop(name, None)
        if player is not None and player.body is not None and self.physics is not None:
            self.physics.world.remove_body(player.body)
            player.body = None

    def load_map(self, map_data: MapData, props: list[PropData]) -> None:
        self.map = GameMap(map_data)
        self.prop_manager.load_props(props)
        self.build_physics(map_data)

    def build_physics(self, map_data: MapData) -> None:
        """Bodies for the map, the players and the props, stepped every frame."""
        self.physics = PhysicsServer(PhysicsWorld())
        self.physics.pre_step.append(self._drive_players)
        self.physics.post_step.append(self._sync_bodies)
        self.physics.post_step.append(self._update_bullets)
        self.bullets = {}
        self.predicted_bullets = {}
        world = self.physics.world
        for body in build_map_colliders(map_data):
            world.add_body(body)

        for player in (self.player, *self.players.values()):
            self._add_player_body(player)

        self.prop_bodies = []
        for prop in self.prop_manager.props:
            body = make_prop_body(prop.type_id, prop.pos, prop.data.entity_id, owner=prop)
            world.add_body(body)
            self.prop_bodies.append((prop, body))

    def _add_player_body(self, player: Player) -> None:
        player.body = make_player_body(player.position, owner=player)
        self.physics.world.add_body(player.body)

    def _drive_players(self, dt: float) -> None:
        # remote players are driven by the last input the server reported for them
        for player in (self.player, *self.players.values()):
            if not player.is_dead:
                apply_player_drive(player.body, player.data, dt)

    def _sync_bodies(self, dt: float) -> None:
        for player in (self.player, *self.players.values()):
            player.data.x, player.data.y = player.body.position
        for prop, body in self.prop_bodies:
            prop.pos = body.position

    def _update_bullets(self, dt: float) -> None:
        """After a physics step: kill bullets that touched something (other than
        their shooter) or ran out of lifetime.

        Our own unconfirmed bullets are dropped after PREDICTED_BULLET_TIMEOUT
        when online. Offline (sandbox, no world state ever) they live their
        whole lifetime; dead ones are dropped after the timeout too.
        """
        for body, other in self.physics.world.trigger_events_for(Layer.BULLET):
            bullet: Bullet = body.collider.owner
            if not bullet.ignores(other):
                self.kill_bullet(bullet)
        for bullet in self.all_bullets():
            bullet.data.step(dt)
            if not bullet.alive:
                self.kill_bullet(bullet)

        online = self.server_tick is not None
        for shot_seq, bullet in list(self.predicted_bullets.items()):
            if bullet.data.age > PREDICTED_BULLET_TIMEOUT and (online or not bullet.alive):
                self.kill_bullet(bullet)
                del self.predicted_bullets[shot_seq]

    def apply_world_state(self, message: Message) -> None:
        """Snap every player and prop to the server's state, replay the inputs
        the server hasn't applied yet on top of it, then keep simulating
        locally until the next one. States older than the last one applied
        are ignored."""
        if self.server_tick is not None and message.tick <= self.server_tick:
            return
        self.server_tick = message.tick
        self.acked_input_seq = message.last_input_seq

        drawn_before = self.player.draw_position
        local_state_received = False
        for state in message.players:
            if state.name == self.player.name:
                self.apply_player_state(self.player, state, local=True)
                local_state_received = True
            else:
                self.apply_player_state(self.get_player(state.name), state, local=False)
        for state in message.props:
            self.apply_prop_state(state)
        self.apply_bullet_states(message.players, message.bullets)
        
        if local_state_received:
            self.reconcile_local_player(message.last_input_seq)
            self.player.smooth_correction(drawn_before)

    def reconcile_local_player(self, acked_seq: int) -> None:
        """Replay the inputs after `acked_seq` on top of the server's state just applied."""
        if self.acknowledge_inputs is None:
            return
        inputs = self.acknowledge_inputs(acked_seq)

        # Missing inputs means that the replay would not be exact, so no reconciliation
        if not inputs or inputs[0].seq != acked_seq + 1:
            return
        if self.physics is None or self.player.body is None or self.player.is_dead:
            return
        self.replay_inputs(inputs)

    def replay_inputs(self, inputs) -> None:
        """Re-simulate our player and the props one step per input, from the server's state.
        Afterwards our current input and morph are put back."""
        player, body = self.player, self.player.body
        world = self.physics.world
        dt = self.physics.dt
        # Freeze other players (replaying them means guessing their input, so they
        # jump back when they turn) and bullets (their hit hook doesn't run here)
        frozen = [
            other for other in world.bodies
            if other is not body
            and other.collider.layer & (Layer.PLAYER | Layer.BULLET)
            and not other.frozen
        ]
        velocities = [Vec2(other.velocity) for other in frozen]
        move = (player.data.move_x, player.data.move_y)
        for other in frozen:
            other.frozen = True
        try:
            for pending in inputs:
                player.data.move_x, player.data.move_y = pending.move_x, pending.move_y
                set_player_morph(body, pending.morph_type)
                apply_player_drive(body, player.data, dt)
                world.step(dt)
        finally:
            player.data.move_x, player.data.move_y = move
            set_player_morph(body, player.morph_type)
            # Unfreeze and restore their velocities
            for other, velocity in zip(frozen, velocities):
                other.frozen = False
                other.velocity = velocity
        self._sync_bodies(dt)

    def apply_bullet_states(self, players: list[PlayerState], states: list[BulletState]) -> None:
        """Match the server's bullets: snap known ones, adopt our own local bullet
        for a shot the server confirmed, create the others, and drop the ones
        the server no longer has."""
        if self.physics is None:
            return
        seen = set()
        for state in states:
            seen.add(state.bullet_id)
            bullet = self.bullets.get(state.bullet_id)
            if bullet is None:
                shooter = players[state.shooter].name if state.shooter < len(players) else None
                if shooter == self.player.name:
                    bullet = self.predicted_bullets.pop(state.shot_seq, None)
                if bullet is None:
                    bullet = self.spawn_bullet(shooter, state.shot_seq, (state.x, state.y), (state.vx, state.vy))
                bullet.data.bullet_id = state.bullet_id
                self.bullets[state.bullet_id] = bullet
            if bullet.alive:
                bullet.body.position = (state.x, state.y)
                bullet.body.velocity = (state.vx, state.vy)

        for bullet_id in [bullet_id for bullet_id in self.bullets if bullet_id not in seen]:
            self.kill_bullet(self.bullets.pop(bullet_id))

    @staticmethod
    def apply_player_state(player: Player, state: PlayerState, local: bool) -> None:
        """Correct a player (and its body) with the server's authoritative state.

        The local player keeps its own input (move direction, aim) and morph, since
        the client owns those and the server's copy may be one update behind.
        """
        player.position = Vec2(state.x, state.y)
        if player.body is not None:
            player.body.velocity = (state.vx, state.vy)
        player.current_speed = state.speed
        player.hp = state.hp
        if not local:
            player.move_dir = (state.move_x, state.move_y)
            player.morph_type = state.morph_type
            player.data.aim_angle = state.aim_angle

    def apply_prop_state(self, state: PropState) -> None:
        if not 0 <= state.entity_id < len(self.prop_bodies):
            return  # unknown prop (e.g. a state from before the map load)
        prop, body = self.prop_bodies[state.entity_id]
        body.position = (state.x, state.y)
        body.velocity = (state.vx, state.vy)
        prop.pos = body.position

    def draw(self, local_player_name: str) -> None:
        if self.map is not None:
            self.map.draw()
        self.prop_manager.draw()
        for bullet in self.all_bullets():
            if bullet.alive:
                bullet.draw()

        for name, player in self.players.items():
            if name != local_player_name:
                player.draw()

        self.player.draw()

    # ---------------------------------------------------------- debug overlay

    def draw_colliders(self, renderer: Renderer) -> None:
        """Outline every collider; moving bodies also get a line along their velocity."""
        if self.physics is None:
            return
        visible_left, visible_top, visible_right, visible_bottom = self.camera.visible_bounds()
        for body in self.physics.world.bodies:
            min_x, min_y, max_x, max_y = body.bounds()
            if (
                max_x < visible_left
                or min_x > visible_right
                or max_y < visible_top
                or min_y > visible_bottom
            ):
                continue

            collider = body.collider
            color = TRIGGER_COLOR if collider.is_trigger else COLLIDER_COLORS.get(collider.layer, (255, 255, 255))
            center = collider.center(body.position)
            if isinstance(collider.shape, Circle):
                renderer.draw_circle(color, center, collider.shape.radius, width=1)
            else:
                # in screen space, so fractional world positions aren't truncated
                top_left = renderer.world_to_screen((min_x, min_y))
                size = ((max_x - min_x) * renderer.zoom, (max_y - min_y) * renderer.zoom)
                renderer.draw_rect(color, top_left, size, width=1, ui=True)

            if body.kind is not BodyKind.STATIC and body.velocity:
                renderer.draw_line(color, center, center + body.velocity * VELOCITY_LINE_TIME)

    def debug_physics_lines(self) -> list[str]:
        if self.physics is None:
            return ["no map loaded yet"]
        world = self.physics.world
        static = sum(body.kind is BodyKind.STATIC for body in world.bodies)
        return [
            f"tick    {self.physics.tick}  ({self.physics.rate} Hz)",
            f"server  tick {self.server_tick}  acked input {self.acked_input_seq}",
            f"bodies  {len(world.bodies)}  ({static} static, {len(world.bodies) - static} moving)",
            f"contacts {len(world.contacts)}  triggers {len(world.trigger_events)}",
            f"props   {len(self.prop_manager.props)}",
            f"camera  ({self.camera.x:7.1f}, {self.camera.y:7.1f})  zoom {self.camera.zoom:.2f}",
        ]

    def debug_player_lines(self) -> list[str]:
        player = self.player
        body = player.body
        lines = [
            f"{player.name} (you)  {player.state.name}, facing {player.facing}",
            f"pos     ({player.position.x:7.1f}, {player.position.y:7.1f})",
            f"input   ({player.move_dir.x:+.0f}, {player.move_dir.y:+.0f})  speed {player.current_speed:5.1f}",
            f"morph   {player.morph_type.name}",
        ]
        if body is not None:
            shape = body.collider.shape
            shape_text = f"circle r={shape.radius:g}" if isinstance(shape, Circle) else f"box {shape.size[0]:g}x{shape.size[1]:g}"
            lines += [
                f"vel     ({body.velocity.x:+7.1f}, {body.velocity.y:+7.1f})  |v| {body.velocity.length():5.1f}",
                f"body    {shape_text}  mass {body.mass:g}  drag {body.linear_drag:g}",
            ]
        prop = self.get_nearest_prop()
        if prop is not None:
            lines.append(f"nearest {prop.type_id.name} at {prop.distance_to(player.position):.1f}")
        for name, other in self.players.items():
            speed = other.body.velocity.length() if other.body is not None else 0.0
            lines.append(
                f"{name:<8.8} ({other.position.x:6.1f}, {other.position.y:6.1f}) |v| {speed:5.1f} {other.morph_type.name}"
            )
        return lines

    def close(self) -> None:
        self.debug_overlay.remove_world_layer("colliders")
        self.debug_overlay.remove_section("Physics")
        self.debug_overlay.remove_section("Players")
        if self.renderer.camera is self.camera:
            self.renderer.detach_camera()
        self.event_manager.unregister_handler(EventType.MESSAGE_RECEIVED, self.handle_message_event)
        self.event_manager.unregister_handler(EventType.GUN_SHOT, self.handle_gun_shot)
