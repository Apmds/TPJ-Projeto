from client.menus.main_menu import MainMenu
from client.menus.game_menu import GameMenu
from client.menus.server_menu import ServerMenu
from client.menus.waiting_menu import WaitingMenu
from client.menus.key_remap_menu import KeyRemapMenu
from client.debug_overlay import DebugOverlay
from client.event_manager import Event, EventManager, EventType
from client.input.input_handler import InputHandler
from client.input.input_settings import load_input_map
from client.local_server import LocalServer
from client.renderer.renderer import Renderer

HOST_CONNECT_TIMEOUT = 1.0  # seconds a hosted server gets to start and accept us
SESSION_MENUS = (WaitingMenu, GameMenu)  # menus that keep a session (and a hosted server) alive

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
        self.event_manager.register_handler(EventType.SERVER_JOINED, self.handle_server_joined)
        self.event_manager.register_handler(EventType.GAME_STARTED, self.handle_game_started)
        self.event_manager.register_handler(EventType.GAME_ENDED, self.handle_game_ended)
        self.input_handler = InputHandler.get_instance()
        load_input_map(self.input_handler.input_map)

        self.debug_overlay = DebugOverlay.get_instance()
        self.debug_overlay.add_section("Game", self.debug_lines)

        # server spawned by Host; lives from the Host click until the session ends
        self.local_server: LocalServer | None = None

        self.current_menu = MainMenu()

    def run(self):
        self.running = True
        try:
            while self.running:
                self.event_manager.handle_events()
                if not self.running:
                    break
                self.input_handler.update()

                self.update()

                self.renderer.begin_frame((0, 0, 0))
                self.draw()
                self.renderer.end_frame(60)
        finally:
            self.stop_local_server()  # also on a crash, so the server doesn't outlive us

    def change_menu(self, menu):
        self.current_menu.close()
        if not isinstance(menu, SESSION_MENUS):
            self.end_session()
        self.current_menu = menu

    def end_session(self) -> None:
        """Stop the hosted server (if any) and drop the session's leftover messages."""
        self.stop_local_server()
        # unconsumed network messages must not leak into the next session
        self.event_manager.discard_pending(EventType.MESSAGE_RECEIVED)

    def host_game(self, menu: ServerMenu, player_name: str) -> None:
        """Spawn a local server and have `menu` start joining it; see handle_server_joined."""
        self.stop_local_server()
        self.local_server = LocalServer(ServerMenu.DEFAULT_PORT)
        try:
            self.local_server.start()
        except OSError as error:
            self.local_server = None
            menu.connection_failed(f"Could not host: {error.strerror or error}")
            return
        self.player_name = player_name
        menu.connect(player_name, ServerMenu.DEFAULT_HOST, ServerMenu.DEFAULT_PORT, HOST_CONNECT_TIMEOUT)

    def stop_local_server(self) -> None:
        if self.local_server is not None:
            self.local_server.stop()
            self.local_server = None

    def check_local_server(self) -> None:
        """End the session if the hosted server exited on its own."""
        if self.local_server is None or self.local_server.alive:
            return
        code = self.local_server.exit_code
        self.local_server = None
        self.event_manager.post(Event(
            EventType.CONNECTION_FAILED,
            {"reason": f"Server stopped (exit code {code})"},
        ))

    def update(self):
        self.debug_overlay.update()
        self.check_local_server()
        self.current_menu.update()

    def draw(self):
        self.current_menu.draw()
        self.debug_overlay.draw()

    def debug_lines(self) -> list[str]:
        pressed = [action.name for action, state in self.input_handler.states.items() if state.pressed]
        return [
            f"menu    {type(self.current_menu).__name__}",
            f"hosting {'yes' if self.local_server is not None else 'no'}",
            f"input   {self.input_handler.last_device.name}  pads {len(self.input_handler.joysticks)}",
            f"actions {' '.join(pressed) or '-'}",
        ]

    def handle_quit(self, event: Event) -> bool:
        if isinstance(self.current_menu, SESSION_MENUS):
            self.current_menu.leave()
        self.running = False
        return True

    def handle_connection_failed(self, event: Event) -> bool:
        if isinstance(self.current_menu, ServerMenu):
            # hosting attempt failed: stay here and show why
            self.current_menu.connection_failed(event.get("reason") or "Could not connect")
            self.end_session()
            return True
        if isinstance(self.current_menu, SESSION_MENUS):
            self.current_menu.disconnect()
        self.change_menu(MainMenu())
        return True

    def handle_server_joined(self, event: Event) -> bool:
        menu = event.get("menu")
        if not isinstance(menu, ServerMenu) or menu is not self.current_menu:
            return True  # stale: that server menu was left meanwhile

        network = menu.transfer_network()
        self.change_menu(WaitingMenu(menu.player_name, network))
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
            server_menu = self.current_menu
            connection = server_menu.get_connection(button)
            if connection is not None:
                host, port, player_name = connection
                self.player_name = player_name
                self.change_menu(WaitingMenu(player_name, host=host, port=port))
            else:
                player_name = server_menu.get_host_request(button)
                if player_name is not None:
                    self.host_game(server_menu, player_name)
        if button.text == "Ready":
            if isinstance(self.current_menu, WaitingMenu):
                self.current_menu.set_ready()
        if button.text == "Back":
            if isinstance(self.current_menu, SESSION_MENUS):
                self.current_menu.leave()
            self.change_menu(MainMenu())
        return True
