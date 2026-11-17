import socket
import select
import time
from random import randint

from common.protocol import (
    Connection,
    MessageType,
    Protocol,
    RegisterResponseCode,
)
from client.event_manager import Event, EventManager, EventType
from .menu import Menu
from ui.button import Button
from player.player import Player
from player.controller import PlayerController
import pygame

class GameMenu(Menu):
    def __init__(self, player_name="Player"):
        self.title_font = pygame.font.Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.players: dict[str, Player] = {}
        self.player: Player = Player(randint(100, 1180), randint(100, 620), randint(0, 255), randint(0, 255), randint(0, 255))
        self.controller: PlayerController = PlayerController(self.player)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Back", pygame.Vector2(20, 20), pygame.Vector2(50, 30))
        ]

        HOST = '127.0.0.1'
        PORT = 50007
        self.request_id = 1
        self.registered = False
        self.heartbeat_interval = 2.0
        self.heartbeat_timeout = 5.0
        self.last_heartbeat_sent = time.monotonic()
        self.last_heartbeat_response = time.monotonic()
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.MESSAGE_RECEIVED, self.handle_message)
        self.connection = Connection(
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM), (HOST, PORT)
        )
        print(f"Connecting to game server at {HOST}:{PORT}...")
        #try:
        #    self.connection.connect((HOST, PORT))
        #except OSError as error:
        #    print(f"Unable to connect to game server: {error}")
        #    self.connection.close()
        #    self.connection = None
        #    self.event_manager.post(Event(EventType.CONNECTION_FAILED))
        #    return

        Protocol.send_message(
            self.connection, Protocol.register(self.player_name, self.request_id)
        )
        self.connection.setblocking(False)


    def draw(self, display: pygame.Surface):
        display.fill((0, 0, 0))
        title_surf = self.title_font.render("This is the game", antialias=True, color=pygame.color.Color(255, 0, 0))
        display.blit(title_surf, (1280/2, 720/2))

        for index, (name, player) in enumerate(self.players.items()):
            player_surf = self.title_font.render(
                name, antialias=True, color=pygame.color.Color(255, 255, 255)
            )
            display.blit(player_surf, (20, 100 + index * 40))
            if name != self.player_name.decode("utf-8"):
                player.draw(display)

        for button in self.buttons:
            button.draw(display)

        self.player.draw(display)

    def update(self):
        for button in self.buttons:
            button.update()

        self.controller.update()
        self.player.update(1/60)

        if self.connection is None:
            return

        now = time.monotonic()
        if now - self.last_heartbeat_sent >= self.heartbeat_interval:
            Protocol.send_message(self.connection, Protocol.heartbeat())
            self.last_heartbeat_sent = now

        if now - self.last_heartbeat_response >= self.heartbeat_timeout:
            self.connection_failed()
            return

        Protocol.send_message(
            self.connection,
            Protocol.player_state_update(
                self.player_name,
                self.player.pos.x,
                self.player.pos.y,
                *self.player.color,
            ),
        )

        readable, _, _ = select.select([self.connection.sock], [], [], 0)
        if not readable:
            return

        try:
            message = Protocol.receive_message(self.connection)
        except BlockingIOError:
            return
        except (ConnectionError, ValueError):
            self.connection_failed()
            return

        self.event_manager.post(Event(EventType.MESSAGE_RECEIVED, {"message": message}))

    def handle_message(self, event: Event) -> None:
        message = event.get("message")
        if message is None:
            return

        if message.message_type is MessageType.REGISTER_RESPONSE:
            request_id, response_code = message.data
            if request_id != self.request_id:
                print("Received a registration response for an unknown request.")
                return

            if response_code == RegisterResponseCode.OK:
                self.registered = True
                print("Registered with the game server.")
            elif response_code == RegisterResponseCode.DUPLICATE_USERNAME:
                print("Unable to register: username is already in use.")
                self.connection_failed()
            else:
                print(f"Unable to register: unknown response code {response_code}.")
                self.connection_failed()
            return

        if message.message_type is MessageType.HEARTBEAT:
            self.last_heartbeat_response = time.monotonic()
            return

        if message.message_type is MessageType.PLAYER_LIST_UPDATE:
            self.players = {
                name: self.players.get(name, Player()) for name in message.players
            }
            return

        if message.message_type is MessageType.PLAYER_STATE_UPDATE:
            name = message.name.rstrip(bytes(1)).decode("utf-8", errors="replace")
            player = self.players.setdefault(name, Player())
            player.pos.update(*message.position)
            player.color = message.color
            return

        message.print()

    def disconnect(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def leave(self) -> None:
        if self.connection is not None:
            try:
                Protocol.send_message(self.connection, Protocol.leave_game())
            except OSError:
                pass
        self.disconnect()

    def connection_failed(self) -> None:
        self.disconnect()
        self.event_manager.post(Event(EventType.CONNECTION_FAILED))
