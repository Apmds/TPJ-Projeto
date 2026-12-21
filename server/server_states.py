import logging

from common.config import PREGAME_SECONDS, ROUND_SECONDS
from common.util.fsm import State, Transition
from common.game.enums import GamePhase, PlayerRole
from common.net.messages import (
    HeartbeatMessage,
    MessageType,
    RegisterResponse,
    RegisterResponseCode,
    RoundResultMessage,
)
from common.game.prop_types import PROP_TYPES, PropTypeId
from common.net.protocol import Connection, Protocol

# Server states:
# Waiting room(lets players enter) -(all ready)->
# -> Pregame(add props, load map, stop player joining, timer before round starts, assign roles, simulate physics, hiders play, seekers don't) -(pregame timer ends)->
# -> Gameplay(simulate physics, both players play, round timer) -(time ends, win condition reached)
# -> Waiting room(unready all players, normal waiting room state) -> ...

class ServerState(State):
    """Base server state. Handles the messages that are valid in every state.

    Subclasses override `handle_message` for state-specific messages and fall back
    to `super().handle_message` for the rest. `handle_message` returns the name of a
    transition to fire (see SERVER_TRANSITIONS) or None.
    """

    def handle_message(self, server, conn: Connection, message) -> str | None:
        if message.message_type is MessageType.REGISTER:
            logging.debug(f"Ignoring register from {message.sender!r} in {self.name} state")
            return None

        if not self.verify_sender(server, conn, message):
            return None

        game = server.game

        if message.message_type is MessageType.HEARTBEAT:
            Protocol.send_message(conn, HeartbeatMessage())
        elif message.message_type is MessageType.LEAVE_GAME:
            server.remove_connection(conn)
        elif message.message_type is MessageType.MAP_LOAD_RESPONSE:
            if message.request_id == game.map_request_id:
                logging.debug(f"Map load acknowledged by {conn.address}")
        elif message.message_type is MessageType.PLAYER_INPUT:
            if message.morph_type != PropTypeId.NONE and message.morph_type not in PROP_TYPES:
                logging.warning(f"Invalid morph type {message.morph_type} from {conn.address}")
                return None
            game.queue_player_input(conn, message)
        elif message.message_type is MessageType.SPAWN_BULLET:
            game.spawn_bullet(conn, message)  # only works during gameplay
        else:
            logging.debug(f"Unhandled message type {message.message_type.name} in {self.name} state")
        return None

    def player_left(self, server, player) -> None:
        """Called after a player is removed (left or timed out), before the player list is sent."""
        pass

    @staticmethod
    def verify_sender(server, conn: Connection, message) -> bool:
        '''Check that the name in the message header matches the player registered on the connection.'''
        player = server.game.players.get(conn)
        server_name = player.name if player is not None else None
        if server_name is None or server_name != message.sender:
            logging.warning(
                f"Ids of the message of type {message.message_type.name} from {conn.address} "
                f"don't match (server has {server_name!r}; client has {message.sender!r})"
            )
            return False
        return True

class WaitingRoomState(ServerState):
    """Waiting room. Server awaits connections and for players to be ready."""

    def __init__(self):
        super().__init__("waiting_room")

    def handle_message(self, server, conn: Connection, message) -> str | None:
        game = server.game

        if message.message_type is MessageType.REGISTER:
            name = message.sender
            logging.debug(f"Register request from {name!r}")

            if name in game.get_player_names():
                response_code = RegisterResponseCode.DUPLICATE_USERNAME
            else:
                game.unready_all()
                game.add_player(conn, name)
                response_code = RegisterResponseCode.OK

            Protocol.send_message(conn, RegisterResponse(0, response_code))
            if response_code == RegisterResponseCode.OK:
                game.send_player_list()
            return None

        if message.message_type is MessageType.READY_STATE:
            if not self.verify_sender(server, conn, message):
                return None
            game.players[conn].ready = message.ready
            game.send_player_list()
            if message.ready and game.all_ready():
                return "all_ready"
            return None

        return super().handle_message(server, conn, message)

    def player_left(self, server, player) -> None:
        server.game.unready_all()

    def enter(self, server):
        super().enter(server)
        # everyone has to press ready again, and the clients are told the round is over
        server.game.unready_all()
        server.game.send_player_list()
        server.game.start_phase(GamePhase.WAITING_ROOM, 0)

class PreGameState(ServerState):
    def __init__(self):
        super().__init__("pregame")

    def enter(self, server):
        super().enter(server)
        server.game.assign_roles()
        server.game.new_round()     # new props and map id
        server.game.send_map()
        server.game.start_phase(GamePhase.PREGAME, PREGAME_SECONDS)

    def update(self, server):
        server.game.simulate()
        server.game.broadcast_world_state()
        server.game.update_timer()
        if server.game.timer_expired():
            server.event = "pregame_timer_ends"

class GameplayState(ServerState):
    def __init__(self):
        super().__init__("gameplay")

    def enter(self, server):
        super().enter(server)
        server.game.start_phase(GamePhase.GAMEPLAY, ROUND_SECONDS)

    def update(self, server):
        server.game.simulate()
        server.game.broadcast_world_state()
        server.game.update_timer()

        hiders_alive = any(
            player.hp > 0
            for player in server.game.players.values()
            if player.role is PlayerRole.HIDER
        )
        seekers_alive = any(
            player.hp > 0
            for player in server.game.players.values()
            if player.role is PlayerRole.SEEKER
        )
        if not seekers_alive:
            server.game.broadcast(RoundResultMessage(PlayerRole.HIDER))
            server.event = "hiders_win"
        elif not hiders_alive:
            server.game.broadcast(RoundResultMessage(PlayerRole.SEEKER))
            server.event = "seekers_win"
        elif server.game.timer_expired():
            server.game.broadcast(RoundResultMessage(PlayerRole.HIDER))
            server.event = "hiders_win"

    def exit(self, server):
        # back to the waiting room: no bodies until the next round
        server.game.clear_bodies()

class EndState(ServerState):
    """This state only exists to be the final state."""
    def __init__(self):
        super().__init__("end")

__waiting_room_state = WaitingRoomState()
__pregame_state = PreGameState()
__gameplay_state = GameplayState()
__end_state = EndState()
SERVER_STATES = [__waiting_room_state, __pregame_state, __gameplay_state, __end_state]
SERVER_TRANSITIONS = {
    "all_ready": Transition(__waiting_room_state, __pregame_state),
    "pregame_timer_ends": Transition(__pregame_state, __gameplay_state),
    "seekers_win": Transition(__gameplay_state, __waiting_room_state),
    "hiders_win": Transition(__gameplay_state, __waiting_room_state),
}
