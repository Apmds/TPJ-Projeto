import math
from collections.abc import Callable

from client.core.event_manager import Event, EventManager, EventType
from client.menus.menu import Menu
from client.world.game_world import GameWorld
from client.net.network_client import NetworkClient
from client.world.player.controller import PlayerController
from client.renderer.renderer import Font, Renderer
from client.renderer.nine_patch import NinePatch
from client.ui.button import DEFAULT_BUTTON_IMAGE, DEFAULT_BUTTON_MARGINS, Button

from common.net.messages import GamePhase
from common.util.vector import Vec2

class GameMenu(Menu):
    def __init__(
        self,
        player_name="Player",
        network=None,
        roles=None,
        *,
        change_menu: Callable[[Menu], None],
        show_main_menu: Callable[[], None],
    ):
        """`roles`: every player's PlayerRole by name, from the role assign message."""
        super().__init__(change_menu, show_main_menu)
        self.title_font = Font(size=30)
        self.hud_font = Font(size=34)
        self.panel = NinePatch(DEFAULT_BUTTON_IMAGE, DEFAULT_BUTTON_MARGINS)
        self.timer_panel_size = (400, 60)
        self.hp_panel_size = (85, 45)
        self.player_name = player_name.encode("utf-8")[:16]
        self.event_manager = EventManager.get_instance()
        self.world = GameWorld(self.player_name.decode("utf-8", errors="replace"), roles)
        self.controller = PlayerController(self.world.player)
        self.network = network if network is not None else NetworkClient(self.player_name)
        self.network.clear_pending_inputs()  # inputs left over from the last round
        self.world.acknowledge_inputs = self.network.acknowledge_inputs
        # runs before the GameWorld's handler, which spawns the local bullet
        self.event_manager.register_handler(EventType.GUN_SHOT, self.handle_gun_shot, priority=10)

        self.buttons = [
            Button(
                (0, 255, 0),
                "Back",
                Vec2(20, 20),
                Vec2(85, 45),
                on_click=lambda _: self.show_main_menu(),
            )
        ]

    def draw(self):
        center_x = self.renderer.display.width / 2
        center_y = self.renderer.display.height / 2
        self.renderer.draw_text(self.title_font, "This is the game", (center_x, center_y), (255, 0, 0), ui=True)

        self.renderer.draw_text(self.title_font, f"Role: {self.role_name}", (center_x - 50, 100), (255, 255, 255), ui=True)

        self.world.draw(self.player_name.decode("utf-8"))

        self.draw_buttons()

        top_row_y = self.buttons[0].center_y
        display_width = self.renderer.display.width
        timer_pos = (
            (display_width - self.timer_panel_size[0]) // 2,
            top_row_y - self.timer_panel_size[1] // 2,
        )
        self.panel.draw(timer_pos, self.timer_panel_size, ui=True)
        self.renderer.draw_text(
            self.hud_font,
            self.timer_text(),
            self.panel.content_rect((timer_pos, self.timer_panel_size)).center,
            (255, 255, 255),
            centered=True,
            ui=True,
        )

        hp_text = f"HP: {self.world.player.hp}"
        hp_pos = (
            display_width - 20 - self.hp_panel_size[0],
            top_row_y - self.hp_panel_size[1] // 2,
        )
        self.panel.draw(hp_pos, self.hp_panel_size, ui=True)
        self.renderer.draw_text(
            self.hud_font,
            hp_text,
            self.panel.content_rect((hp_pos, self.hp_panel_size)).center,
            (255, 255, 255),
            centered=True,
            ui=True,
        )

    def update(self):
        self.update_buttons()

        for command in self.controller.update():
            command.execute(self.world, self.world.player)

        try:
            self.world.update(1 / 60)
            self.network.update(self.world.player)
        except ConnectionError:
            self.connection_failed()
            return

        if self.world.phase is GamePhase.WAITING_ROOM:
            self.event_manager.post(Event(
                EventType.GAME_ENDED,
                {"winning_role": self.world.winning_role},
            ))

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

    @property
    def role_name(self) -> str:
        return self.world.player.role.name.title()

    def timer_text(self) -> str:
        seconds = math.ceil(self.world.timer.seconds_left)
        role = self.role_name
        if self.world.phase is GamePhase.PREGAME:
            action = "wait" if self.world.is_frozen() else "hide!"
            return f"You are the {role}: {action} {seconds}"
        if self.world.phase is GamePhase.GAMEPLAY:
            return f"{role}: time left {seconds // 60}:{seconds % 60:02d}"
        return "Round over"
