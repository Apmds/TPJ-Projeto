from client.menus.main_menu import MainMenu
from client.menus.game_menu import GameMenu
from client.menus.server_menu import ServerMenu
from client.menus.waiting_menu import WaitingMenu
from client.menus.key_remap_menu import KeyRemapMenu
from client.ui.debug_overlay import DebugOverlay
from client.core.event_manager import Event, EventManager, EventType
from client.input.input_handler import InputHandler
from client.input.input_settings import load_input_map
from client.renderer.renderer import Renderer

class Game:
    def __init__(self):
        self.renderer = Renderer.get_instance()
        self.renderer.init_display((1280, 720))
        self.player_name = ""
        self.running = False
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.QUIT, self.handle_quit)
        self.event_manager.register_handler(EventType.BUTTON_CLICK, self.handle_button_click)
        self.event_manager.register_handler(
            EventType.CONNECTION_FAILED, self.handle_connection_failed
        )
        self.event_manager.register_handler(EventType.GAME_STARTED, self.handle_game_started)
        self.event_manager.register_handler(EventType.GAME_ENDED, self.handle_game_ended)
        self.input_handler = InputHandler.get_instance()
        load_input_map(self.input_handler.input_map)

        self.debug_overlay = DebugOverlay.get_instance()
        self.debug_overlay.add_section("Game", self.debug_lines)

        self.current_menu = MainMenu()

    def run(self):
        self.running = True
        while self.running:
            self.event_manager.handle_events()
            if not self.running:
                break
            self.input_handler.update()

            self.update()

            self.renderer.begin_frame((0, 0, 0))
            self.draw()
            self.renderer.end_frame(60)

    def change_menu(self, menu):
        self.current_menu.close()
        if isinstance(menu, MainMenu):
            # Session over: unconsumed network messages must not leak into the next one.
            self.event_manager.discard_pending(EventType.MESSAGE_RECEIVED)
        self.current_menu = menu

    def update(self):
        self.debug_overlay.update()
        self.current_menu.update()

    def draw(self):
        self.current_menu.draw()
        self.debug_overlay.draw()

    def debug_lines(self) -> list[str]:
        pressed = [action.name for action, state in self.input_handler.states.items() if state.pressed]
        return [
            f"menu    {type(self.current_menu).__name__}",
            f"input   {self.input_handler.last_device.name}  pads {len(self.input_handler.joysticks)}",
            f"actions {' '.join(pressed) or '-'}",
        ]

    def handle_quit(self, event: Event) -> bool:
        if isinstance(self.current_menu, (GameMenu, WaitingMenu)):
            self.current_menu.leave()
        self.running = False
        return True

    def handle_connection_failed(self, event: Event) -> bool:
        if isinstance(self.current_menu, (GameMenu, WaitingMenu)):
            self.current_menu.disconnect()
        self.change_menu(MainMenu())
        return True

    def handle_game_started(self, event: Event) -> bool:
        if not isinstance(self.current_menu, WaitingMenu):
            return False  # keep pending until the waiting menu is active

        network = self.current_menu.transfer_network()
        player_name = self.current_menu.player_name.decode("utf-8", errors="replace")
        self.change_menu(GameMenu(player_name, network, event.get("roles")))
        return True

    def handle_game_ended(self, event: Event) -> bool:
        if not isinstance(self.current_menu, GameMenu):
            return False

        network = self.current_menu.transfer_network()
        player_name = self.current_menu.player_name.decode("utf-8", errors="replace")
        self.change_menu(WaitingMenu(player_name, network, event.get("winning_role")))
        return True

    def handle_button_click(self, event: Event) -> bool:
        button = event.get("button")
        if button is None:
            return True

        active_buttons = getattr(self.current_menu, "buttons", ())
        if button not in active_buttons:
            return True  # stale button from a previous menu
        
        if button.text == "Quit":
            self.running = False
        if button.text == "Play":
            self.change_menu(ServerMenu())
        if button.text == "Options" and isinstance(self.current_menu, MainMenu):
            self.change_menu(KeyRemapMenu(self.input_handler))
        if isinstance(self.current_menu, KeyRemapMenu) and self.current_menu.handle_button_click(button):
            return True
        if isinstance(self.current_menu, ServerMenu):
            connection = self.current_menu.get_connection(button)
            if connection is not None:
                host, port, player_name = connection
                self.player_name = player_name
                self.change_menu(WaitingMenu(player_name, host=host, port=port))
        if button.text == "Ready":
            if isinstance(self.current_menu, WaitingMenu):
                self.current_menu.set_ready()
        if button.text == "Back":
            if isinstance(self.current_menu, (GameMenu, WaitingMenu)):
                self.current_menu.leave()
            self.change_menu(MainMenu())
        return True
