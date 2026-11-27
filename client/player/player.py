from pathlib import Path

import pygame

from client.animation.animation import Animation
from client.animation.animation_player import AnimationPlayer
from common.fsm import FSM, State, Transition
from common.player_data import PlayerData

SPRITESHEET_PATH = Path(__file__).resolve().parent.parent / "assets" / "player" / "player_spritesheet.png"
SHEET_ROWS = 4  # rows: down, up, left, right
SHEET_COLS = 4  # cols: idle1, idle2, running1, running2
DIRECTIONS = ("down", "up", "left", "right")
ANIM_FPS = 4


def _make_animation_player() -> AnimationPlayer:
    animations = AnimationPlayer()
    for row, direction in enumerate(DIRECTIONS):
        animations.add(
            f"idle_{direction}",
            Animation(SPRITESHEET_PATH, SHEET_ROWS, SHEET_COLS, [(row, 0), (row, 1)], ANIM_FPS),
        )
        animations.add(
            f"running_{direction}",
            Animation(SPRITESHEET_PATH, SHEET_ROWS, SHEET_COLS, [(row, 2), (row, 3)], ANIM_FPS),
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
    def __init__(self) -> None:
        super().__init__("running")

    def update(self, player):
        if not player.move_dir:
            return
        if player.current_speed < player.max_speed:
            player.current_speed = min(
                player.max_speed, player.current_speed + player.acceleration * player.dt
            )
        player.position += player.move_dir.normalize() * player.current_speed * player.dt


class DeadState(State):
    def __init__(self) -> None:
        super().__init__("dead")

    def enter(self, player):
        super().enter(player)
        player.move_dir = pygame.Vector2()
        player.current_speed = 0


class Player:
    def __init__(self, x=320, y=240, r=240, g=240, b=240, name="Player"):
        self._data = PlayerData(name, x, y, r, g, b)
        self.move_dir = pygame.Vector2()
        self.base_speed = 250
        self.max_speed = 500
        self.acceleration = 100  # Speed increase per second
        self.current_speed = self.base_speed
        self.radius = 20
        self.dt = 0.0
        self.facing = "down"
        self._last_pos = self.position
        self.animation_player = _make_animation_player()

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

    @property
    def name(self) -> str:
        return self._data.name

    @name.setter
    def name(self, name: str) -> None:
        if not isinstance(name, str):
            raise TypeError("name must be str")
        self._data.name = name

    @property
    def position(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.x, self._data.y)

    @position.setter
    def position(self, position) -> None:
        if not hasattr(position, "x") or not hasattr(position, "y"):
            raise TypeError("position must have x and y")
        self._data.x = position.x
        self._data.y = position.y

    @property
    def morphed(self) -> bool:
        return self._data.morphed

    @morphed.setter
    def morphed(self, morphed: bool) -> None:
        if not isinstance(morphed, bool):
            raise TypeError("morphed must be bool")
        self._data.morphed = morphed

    @property
    def morph_size(self) -> pygame.Vector2:
        return pygame.Vector2(self._data.morph_width, self._data.morph_height)

    @morph_size.setter
    def morph_size(self, size) -> None:
        if size.x < 0 or size.y < 0:
            raise ValueError("morph size cannot be negative")
        self._data.morph_width = int(size.x)
        self._data.morph_height = int(size.y)

    def toggle_morph(self, prop=None) -> None:
        if self.morphed:
            self.morphed = False
            self._data.morph_width = 0
            self._data.morph_height = 0
            return

        if prop is None:
            return

        self.morph_size = prop.size
        self.morphed = True

    def draw(self, surface):
        if self.morphed:
            pygame.draw.rect(
                surface,
                (180, 180, 180),
                pygame.Rect(
                    int(self.position.x - self._data.morph_width / 2),
                    int(self.position.y - self._data.morph_height / 2),
                    self._data.morph_width,
                    self._data.morph_height,
                ),
            )
            return

        self.animation_player.draw(surface, self.position)

    @property
    def ready(self) -> bool:
        return self._data.ready

    @ready.setter
    def ready(self, ready: bool) -> None:
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")
        self._data.ready = ready

    def update(self, dt):
        self.dt = dt

        event = None
        if self.fsm.current is self.idle_state and self.move_dir:
            event = "run"
        elif self.fsm.current is self.running_state and not self.move_dir:
            event = "stop"
        self.fsm.update(event, self)
        self._update_animation(dt)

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
