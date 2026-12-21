"""Game rules shared by the server and the clients."""
from common.net.messages import GamePhase, PlayerRole
from common.game.player_data import PlayerData


def is_frozen(phase: GamePhase, player: PlayerData) -> bool:
    """During the pregame the seeker waits (can't move) while the hiders hide."""
    return phase is GamePhase.PREGAME and player.role is PlayerRole.SEEKER


def can_shoot(phase: GamePhase, player: PlayerData) -> bool:
    """Only a living, unmorphed seeker can shoot, and only during gameplay."""
    return (
        phase is GamePhase.GAMEPLAY
        and player.role is PlayerRole.SEEKER
        and player.hp > 0
        and not player.morphed
    )
