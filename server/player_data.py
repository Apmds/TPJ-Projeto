from common.protocol import PlayerStateUpdateMessage, Protocol

class PlayerData:
    def __init__(self, name, x, y, r, g, b, ready=False):
        self.name = name
        self.x = x
        self.y = y
        self.r = r
        self.g = g
        self.b = b
        self.ready = ready

    def asPlayerStateUpdateMessage(self) -> PlayerStateUpdateMessage:
        return Protocol.player_state_update(self.name, self.x, self.y, self.r, self.g, self.b)

    @staticmethod
    def fromPlayerStateUpdateMessage(message: PlayerStateUpdateMessage) -> PlayerData:
        return PlayerData(message.name, message.position[0], message.position[1], message.color[0], message.color[1], message.color[2])
