import math

from client.event_manager import Event, EventManager, EventType
from client.game_world import GameWorld
from client.network_client import NetworkClient
from client.renderer import Font, Renderer
from .menu import Menu
from client.ui.button import Button
from client.ui.text_box import TextBox
import pygame
import math

from common.messages import GamePhase, PlayerRole

class GameMenu(Menu):
    def __init__(self, player_name="Player", role=None, network=None, roles=None):
        """`roles`: every player's PlayerRole by name, from the role assign message."""
        self.renderer = Renderer.get_instance()
        self.title_font = Font(size=30)
        self.player_name = player_name.encode("utf-8")[:16]
        self.event_manager = EventManager.get_instance()
        self.role = role
        seekers = {name for name, player_role in (roles or {}).items() if player_role == PlayerRole.SEEKER}
        self.world = GameWorld(self.player_name.decode("utf-8", errors="replace"), seekers, role)
        self.network = network if network is not None else NetworkClient(self.player_name)
        # runs before the GameWorld's handler, which spawns the local bullet
        self.event_manager.register_handler(EventType.GUN_SHOT, self.handle_gun_shot, priority=10)

        self.buttons = [
            Button(pygame.color.Color(0, 255, 0), "Back", pygame.Vector2(20, 20), pygame.Vector2(50, 30))
        ]

    def draw(self):
        self.renderer.draw_text(self.title_font, "This is the game", (1280/2, 720/2), pygame.Color(255, 0, 0), ui=True)

        try:
            role_name = PlayerRole(self.role).name.title()
        except (TypeError, ValueError):
            role_name = str(self.role)
        self.renderer.draw_text(self.title_font, f"Role: {role_name}", (1280/2 - 50, 100), pygame.Color(255, 255, 255), ui=True)

        self.world.draw(self.player_name.decode("utf-8"))

        for button in self.buttons:
            button.draw()

        self.renderer.draw_text(self.title_font, self.timer_text(), (1280/2, 50), pygame.Color(255, 255, 255), ui=True)

    def update(self):
        for button in self.buttons:
            button.update()

        try:
            self.world.update(1 / 60)
            self.network.update(self.world.player)
        except ConnectionError:
            self.connection_failed()
            return

        if self.world.phase is GamePhase.WAITING_ROOM:
            self.event_manager.post(Event(EventType.GAME_ENDED))

    def handle_gun_shot(self, event: Event) -> bool:
        """Tell the server about our shot. Not consumed: the world still spawns
        the local bullet."""
        direction = event.get("direction")
        self.network.send_shot(event.get("shot_seq"), math.atan2(direction.y, direction.x))
        return False

    def disconnect(self) -> None:
        if self.network is not None:
            self.network.disconnect()

    def leave(self) -> None:
        if self.network is not None:
            self.network.leave()

    def transfer_network(self):
        network = self.network
        self.network = None
        return network

    def connection_failed(self) -> None:
        self.disconnect()
        self.event_manager.post(Event(EventType.CONNECTION_FAILED))

    def close(self) -> None:
        self.event_manager.unregister_handler(EventType.GUN_SHOT, self.handle_gun_shot)
        self.world.close()
        self.leave()

    def timer_text(self) -> str:
        seconds = math.ceil(self.world.timer.seconds_left)
        try:
            role = PlayerRole(self.role).name.title()
        except (TypeError, ValueError):
            role = "Unknown"
        if self.world.phase is GamePhase.PREGAME:
            action = "wait" if self.world.is_frozen() else "hide!"
            return f"You are the {role}: {action} {seconds}"
        if self.world.phase is GamePhase.GAMEPLAY:
            return f"{role}: time left {seconds // 60}:{seconds % 60:02d}"
        return "Round over"
