from common.protocol import Protocol
from common.messages import PlayerStateUpdateMessage
from common.prop_types import PropTypeId

class PlayerData:
    def __init__(
        self,
        name,
        x,
        y,
        ready=False,
        morph_type=PropTypeId.NONE,
    ):
        self.name = name
        self.x = x
        self.y = y
        self.ready = ready
        self.morph_type = morph_type  # PropTypeId the player is disguised as, NONE if not morphed

    @property
    def morphed(self) -> bool:
        return self.morph_type != PropTypeId.NONE

    def asPlayerStateUpdateMessage(self) -> PlayerStateUpdateMessage:
        return Protocol.player_state_update(
            self.name,
            self.x,
            self.y,
            self.morph_type,
        )

    @staticmethod
    def fromPlayerStateUpdateMessage(message: PlayerStateUpdateMessage) -> PlayerData:
        return PlayerData(
            message.name,
            message.position[0],
            message.position[1],
            morph_type=message.morph_type,
        )
