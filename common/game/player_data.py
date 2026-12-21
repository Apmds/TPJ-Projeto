from common.game.enums import PlayerRole
from common.config import BASE_SPEED, HIDER_MAX_HP, SEEKER_MAX_HP
from common.game.prop_types import PropTypeId

class PlayerData:
    def __init__(
        self,
        name,
        x,
        y,
        ready=False,
        morph_type=PropTypeId.NONE,
        speed=BASE_SPEED,
        move_x=0,
        move_y=0,
        hp=HIDER_MAX_HP,
        aim_angle=0.0,
        role=PlayerRole.HIDER,
    ):
        self.name = name
        self.x = x
        self.y = y
        self.ready = ready
        self.morph_type = morph_type  # PropTypeId the player is disguised as, NONE if not morphed
        self.speed = speed  # Current movement speed (accelerates while moving)
        self.move_x = move_x  # Input move direction (not normalized; 0, 0 = not moving)
        self.move_y = move_y
        self.input_seq = 0  # sequence number of the last input applied (server side)
        self.hp = hp  # Hit points left
        self.aim_angle = aim_angle  # Gun direction in radians: atan2(dy, dx) in world coords (y down)
        self.role = role  # PlayerRole for the current round, set when the server assigns roles

    @property
    def morphed(self) -> bool:
        return self.morph_type != PropTypeId.NONE

    @property
    def max_hp(self) -> int:
        """Hp at the start of a round, set by the role."""
        return SEEKER_MAX_HP if self.role is PlayerRole.SEEKER else HIDER_MAX_HP

    def reset_for_round(self) -> None:
        """Restore all state that is owned by a round."""
        self.hp = self.max_hp
        self.morph_type = PropTypeId.NONE
        self.speed = BASE_SPEED
        self.move_x = self.move_y = 0
        self.aim_angle = 0.0
