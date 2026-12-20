import select
import socket
import time
from collections import deque
from typing import NamedTuple

from common.protocol import Connection, Protocol
from common.messages import Message, MessageType, RegisterResponseCode
from client.event_manager import Event, EventManager, EventType

# Inputs kept for replay: 1 s at one input per frame. If the server falls further
# behind, the oldest are dropped and can't be replayed (see acknowledge_inputs).
MAX_PENDING_INPUTS = 60
# REGISTER is resent at this rate until answered: the server may not be up yet or the datagram lost
REGISTER_RETRY_INTERVAL = 0.1


class PendingInput(NamedTuple):
    """A player input the server hasn't acknowledged yet, kept to replay on top of the server's state."""

    seq: int
    move_x: int
    move_y: int
    morph_type: int


class NetworkClient:
    def __init__(self, player_name: bytes, host="127.0.0.1", port=50007):
        self.player_name = player_name[:16]
        self.heartbeat_interval = 2.0
        self.heartbeat_timeout = 5.0
        self.last_heartbeat_sent = time.monotonic()
        self.last_heartbeat_response = time.monotonic()
        self.registered = False
        self.ready = False
        self.input_seq = 0  # sequence number of the last PLAYER_INPUT sent
        # inputs sent but not acknowledged by a world state yet, oldest first
        self.pending_inputs: deque[PendingInput] = deque(maxlen=MAX_PENDING_INPUTS)

        self.connection = Connection(
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM), (host, port)
        )
        self.connection.setblocking(False)
        print(f"Connecting to game server at {host}:{port}...")
        self._send_register()

    def _send_register(self) -> None:
        Protocol.send_message(self.connection, Protocol.register(self.player_name))
        self.last_register_sent = time.monotonic()

    def set_ready(self, ready: bool = True) -> None:
        if self.connection is None or not self.registered:
            return
        if not isinstance(ready, bool):
            raise TypeError("ready must be bool")
        Protocol.send_message(self.connection, Protocol.ready_state(ready, self.player_name))
        self.ready = ready

    def send_shot(self, shot_seq: int, aim_angle: float) -> None:
        """Ask the server to spawn a bullet for shot number `shot_seq`."""
        if self.connection is None:
            return
        Protocol.send_message(self.connection, Protocol.spawn_bullet(shot_seq, aim_angle, self.player_name))

    def update(self, player=None) -> None:
        if self.connection is None:
            return

        now = time.monotonic()
        if not self.registered and now - self.last_register_sent >= REGISTER_RETRY_INTERVAL:
            self._send_register()

        if now - self.last_heartbeat_sent >= self.heartbeat_interval:
            Protocol.send_message(self.connection, Protocol.heartbeat(self.player_name))
            self.last_heartbeat_sent = now

        if now - self.last_heartbeat_response >= self.heartbeat_timeout:
            raise ConnectionError("game server heartbeat timed out")

        if player is not None:
            data = player.data
            self.input_seq += 1
            Protocol.send_message(
                self.connection,
                Protocol.player_input(
                    self.input_seq, data.move_x, data.move_y, data.morph_type, data.aim_angle,
                    self.player_name,
                ),
            )
            self.pending_inputs.append(
                PendingInput(self.input_seq, data.move_x, data.move_y, data.morph_type)
            )

        self._receive_messages()

    def acknowledge_inputs(self, acked_seq: int) -> list[PendingInput]:
        """Forget the inputs the server has applied (seq <= `acked_seq`) and
        return the rest, oldest first, to replay on top of its state.
        """
        while self.pending_inputs and self.pending_inputs[0].seq <= acked_seq:
            self.pending_inputs.popleft()
        return list(self.pending_inputs)

    def clear_pending_inputs(self) -> None:
        """Forget every unacknowledged input."""
        self.pending_inputs.clear()

    def _receive_messages(self) -> None:
        messages = []
        readable, _, _ = select.select([self.connection.sock], [], [], 0)
        while readable:
            try:
                message = Protocol.receive_message(self.connection)
            except BlockingIOError:
                break
            except ConnectionResetError:
                # Windows: a datagram we sent hit a closed port (server not up yet)
                if self.registered:
                    raise  # server gone mid-session: a normal connection failure
                readable, _, _ = select.select([self.connection.sock], [], [], 0)
                continue

            if message is None:
                readable, _, _ = select.select([self.connection.sock], [], [], 0)
                continue

            if message.message_type is MessageType.HEARTBEAT:
                self.last_heartbeat_response = time.monotonic()
            elif message.message_type is MessageType.REGISTER_RESPONSE:
                self._handle_register_response(message)
            elif message.message_type is MessageType.MAP_LOAD:
                Protocol.send_message(
                    self.connection,
                    Protocol.map_load_response(message.request_id, self.player_name),
                )
                messages.append(message)
            else:
                messages.append(message)

            readable, _, _ = select.select([self.connection.sock], [], [], 0)

        for received_message in messages:
            EventManager.get_instance().post(
                Event(EventType.MESSAGE_RECEIVED, {"message": received_message})
            )

    def _handle_register_response(self, message: Message) -> None:
        if self.registered:
            return  # answer to a resent REGISTER: the server reports our own name as taken
        _, response_code = message.data
        if response_code == RegisterResponseCode.OK:
            self.registered = True
            print("Registered with the game server.")
        elif response_code == RegisterResponseCode.DUPLICATE_USERNAME:
            raise ConnectionError("username is already in use")
        else:
            raise ConnectionError(f"unknown registration response code {response_code}")

    def leave(self) -> None:
        if self.connection is not None:
            try:
                if self.registered:
                    Protocol.send_message(self.connection, Protocol.ready_state(False, self.player_name))
                Protocol.send_message(self.connection, Protocol.leave_game(self.player_name))
            except OSError:
                pass
        self.disconnect()

    def disconnect(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None
