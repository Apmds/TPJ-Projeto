import math

import pygame

from client.animation.animation import Animation
from client.animation.animation_player import AnimationPlayer
from client.event_manager import Event, EventManager, EventType
from client.props.prop import make_prop_animation_player
from common.fsm import FSM, State, Transition
from common.movement import ACCELERATION, BASE_SPEED, MAX_SPEED
from common.physics.body import RigidBody
from common.physics.entities import set_player_morph
from common.messages import PlayerRole
from common.player_data import PlayerData
from common.prop_types import PropTypeId, get_prop_type

SPRITESHEET = "player/player_spritesheet.png"
SHEET_ROWS = 4  # rows: down, up, left, right
SHEET_COLS = 4  # cols: idle1, idle2, running1, running2
DIRECTIONS = ("down", "up", "left", "right")
ANIM_FPS = 4

# A server correction (see GameWorld.apply_world_state) isn't drawn as a jump:
# the jump becomes a drawing offset that fades out, mostly gone after
# CORRECTION_SMOOTH_TIME. Longer than CORRECTION_SNAP_DISTANCE (a spawn, a
# teleport), the player is drawn at the new position at once.
CORRECTION_SMOOTH_TIME = 0.1
CORRECTION_SNAP_DISTANCE = 32


def _make_animation_player() -> AnimationPlayer:
    animations = AnimationPlayer()
    for row, direction in enumerate(DIRECTIONS):
        animations.add(
            f"idle_{direction}",
            Animation(SPRITESHEET, SHEET_ROWS, SHEET_COLS, [(row, 0), (row, 1)], ANIM_FPS),
        )
        animations.add(
            f"running_{direction}",
            Animation(SPRITESHEET, SHEET_ROWS, SHEET_COLS, [(row, 2), (row, 3)], ANIM_FPS),
        )
    animations.play("idle_down")
    return animations


class IdleState(State):
    def __init__(self) -> None:
        super().__init__("idle")

    def enter(self, player):
        super().enter(player)
        player.current_speed = player.base_speed


class RunningState(State):
    """Moving. The physics body moves the player; this state only drives the animation."""

    def __init__(self) -> None:
        super().__init__("running")


class DeadState(State):
    def __init__(self) -> None:
        super().__init__("dead")

    def enter(self, player):
        super().enter(player)
        player.move_dir = pygame.Vector2()
        player.current_speed = 0


class Player:
    def __init__(self, x=320, y=240, name="Player"):
        self._data = PlayerData(name, x, y)
        self.base_speed = BASE_SPEED
        self.max_speed = MAX_SPEED
        self.acceleration = ACCELERATION  # Speed increase per second
        self._body: RigidBody | None = None  # set by the GameWorld once the map is loaded
        self.facing = "down"
        self._last_pos = self.position
        # drawn at position + draw_offset; the offset fades out (see smooth_correction)
        self.draw_offset = pygame.Vector2()
        self.animation_player = _make_animation_player()
        self.morph_animation_player: AnimationPlayer | None = None  # prop sprite while morphed
        self.gun = None

        self.idle_state = IdleState()
        self.running_state = RunningState()
        self.dead_state = DeadState()

        self.fsm = FSM(
            [self.idle_state, self.running_state, self.dead_state],
            {
                "run": Transition(self.idle_state, self.running_state),
                "stop": Transition(self.running_state, self.idle_state),
                "die_idle": Transition(self.idle_state, self.dead_state),
                "die_running": Transition(self.running_state, self.dead_state),
            },
        )

    @property
    def state(self) -> State:
        return self.fsm.current

    @property
    def is_dead(self) -> bool:
        return self.fsm.current is self.dead_state

    def kill(self) -> None:
        if self.is_dead:
            return
        self.fsm.update(f"die_{self.fsm.current.name}", self)
        EventManager.get_instance().post(Event(EventType.PLAYER_DIED, {"name": self.name}))

    @property
    def data(self) -> PlayerData:
        return self._data

    @property
    def move_dir(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.move_x, self._data.move_y)

    @move_dir.setter
    def move_dir(self, direction) -> None:
        self._data.move_x = int(direction[0])
        self._data.move_y = int(direction[1])

    @property
    def current_speed(self) -> float:
        return self._data.speed

    @current_speed.setter
    def current_speed(self, speed: float) -> None:
        self._data.speed = speed

    @property
    def hp(self) -> int:
        return self._data.hp

    @hp.setter
    def hp(self, hp: int) -> None:
        self._data.hp = hp
        if hp <= 0:
            self.kill()

    @property
    def role(self) -> PlayerRole:
        return self._data.role

    @property
    def name(self) -> str:
        return self._data.name

    @name.setter
    def name(self, name: str) -> None:
        if not isinstance(name, str):
            raise TypeError("name must be str")
        self._data.name = name

    @property
    def body(self) -> RigidBody | None:
        return self._body

    @body.setter
    def body(self, body: RigidBody | None) -> None:
        """Attach a physics body: it starts at the player's position, with its morph shape."""
        self._body = body
        if body is not None:
            body.position = self.position
            set_player_morph(body, self.morph_type)

    @property
    def position(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.x, self._data.y)

    @position.setter
    def position(self, position) -> None:
        """Move the player (and its body, if it has one) to `position`."""
        if not hasattr(position, "x") or not hasattr(position, "y"):
            raise TypeError("position must have x and y")
        self._data.x = position.x
        self._data.y = position.y
        if self._body is not None:
            self._body.position = position

    @property
    def draw_position(self) -> pygame.Vector2:
        """Where the player is drawn: its position, plus what's left of a smoothed correction."""
        return self.position + self.draw_offset

    def smooth_correction(self, drawn_before) -> None:
        """The player was just moved by a server correction: keep drawing it
        at `drawn_before` and slide to the new position as the offset fades."""
        offset = pygame.Vector2(drawn_before) - self.position
        if offset.length() > CORRECTION_SNAP_DISTANCE:
            offset = pygame.Vector2()
        self.draw_offset = offset

    @property
    def morphed(self) -> bool:
        return self._data.morphed

    @property
    def morph_type(self) -> PropTypeId:
        return self._data.morph_type

    @morph_type.setter
    def morph_type(self, type_id: int) -> None:
        if type_id != PropTypeId.NONE:
            get_prop_type(type_id)  # raises ValueError on unknown type
        type_id = PropTypeId(type_id)
        if type_id == self._data.morph_type:
            return  # remote players get this every state update; keep the current sprite
        self._data.morph_type = type_id
        if self._body is not None:
            set_player_morph(self._body, type_id)
        self.morph_animation_player = (
            make_prop_animation_player(type_id) if type_id != PropTypeId.NONE else None
        )

    def toggle_morph(self, prop=None) -> None:
        if self.morphed:
            self.morph_type = PropTypeId.NONE
            return

        if prop is None:
            return

        self.morph_type = prop.type_id

    def draw(self):
        if self.morph_animation_player is not None:
            self.morph_animation_player.draw(self.draw_position)
            return

        self.animation_player.draw(self.draw_position)
        if self.gun is not None:
            self.gun.draw()

    @property
    def ready(self) -> bool:
        return self._data.ready

    @ready.setter
    def ready(self, ready: bool) -> None:
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")
        self._data.ready = ready

    def update(self, dt):
        event = None
        if self.fsm.current is self.idle_state and self.move_dir:
            event = "run"
        elif self.fsm.current is self.running_state and not self.move_dir:
            event = "stop"
        self.fsm.update(event, self)
        self._update_animation(dt)
        self.draw_offset *= math.exp(-dt / CORRECTION_SMOOTH_TIME)

    def _update_animation(self, dt: float) -> None:
        # Local player: use input. Remote players: infer from position change since last update.
        pos = self.position
        motion = self.move_dir if self.move_dir else pos - self._last_pos
        self._last_pos = pos
        moving = bool(motion) and not self.is_dead
        if moving:
            if abs(motion.x) > abs(motion.y):
                self.facing = "right" if motion.x > 0 else "left"
            else:
                self.facing = "down" if motion.y > 0 else "up"

        self.animation_player.play(f"{'running' if moving else 'idle'}_{self.facing}")
        self.animation_player.update(dt)
        if self.morph_animation_player is not None:
            self.morph_animation_player.update(dt)
