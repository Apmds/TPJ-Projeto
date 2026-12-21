from enum import IntEnum


class PlayerRole(IntEnum):
    HIDER = 0
    SEEKER = 1


class GamePhase(IntEnum):
    WAITING_ROOM = 0
    PREGAME = 1
    GAMEPLAY = 2
