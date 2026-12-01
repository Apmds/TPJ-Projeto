from common.protocol import Protocol
from common.messages import PlayerStateUpdateMessage
from common.movement import BASE_SPEED
from common.prop_types import PropTypeId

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
    ):
        self.name = name
        self.x = x
        self.y = y
        self.ready = ready
        self.morph_type = morph_type  # PropTypeId the player is disguised as, NONE if not morphed
        self.speed = speed  # Current movement speed (accelerates while moving)
        self.move_x = move_x  # Input move direction (not normalized; 0, 0 = not moving)
        self.move_y = move_y

    @property
    def morphed(self) -> bool:
        return self.morph_type != PropTypeId.NONE

    def asPlayerStateUpdateMessage(self) -> PlayerStateUpdateMessage:
        return Protocol.player_state_update(
            self.name,
            self.x,
            self.y,
            self.speed,
            self.move_x,
            self.move_y,
            self.morph_type,
        )

    @staticmethod
    def fromPlayerStateUpdateMessage(message: PlayerStateUpdateMessage) -> PlayerData:
        return PlayerData(
            message.name,
            message.position[0],
            message.position[1],
            morph_type=message.morph_type,
            speed=message.speed,
            move_x=message.move_dir[0],
            move_y=message.move_dir[1],
        )
