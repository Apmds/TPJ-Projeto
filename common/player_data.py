from common.protocol import Protocol
from common.messages import PlayerStateUpdateMessage

class PlayerData:
    def __init__(
        self,
        name,
        x,
        y,
        r,
        g,
        b,
        ready=False,
        morphed=False,
        morph_width=0,
        morph_height=0,
    ):
        self.name = name
        self.x = x
        self.y = y
        self.r = r
        self.g = g
        self.b = b
        self.ready = ready
        self.morphed = morphed
        self.morph_width = morph_width
        self.morph_height = morph_height

    def asPlayerStateUpdateMessage(self) -> PlayerStateUpdateMessage:
        return Protocol.player_state_update(
            self.name,
            self.x,
            self.y,
            self.r,
            self.g,
            self.b,
            self.morphed,
            self.morph_width,
            self.morph_height,
        )

    @staticmethod
    def fromPlayerStateUpdateMessage(message: PlayerStateUpdateMessage) -> PlayerData:
        return PlayerData(
            message.name,
            message.position[0],
            message.position[1],
            message.color[0],
            message.color[1],
            message.color[2],
            morphed=message.morphed,
            morph_width=message.morph_width,
            morph_height=message.morph_height,
        )
