from client.config import HOST_CONNECT_TIMEOUT, WINDOW_SIZE
from client.menus.main_menu import MainMenu
from client.menus.game_menu import GameMenu
from client.menus.server_menu import ServerMenu
from client.menus.waiting_menu import WaitingMenu
from client.menus.menu import Menu
from client.ui.debug_overlay import DebugOverlay
from client.core.event_manager import Event, EventManager, EventType
from client.input.input_handler import InputHandler
from client.input.input_settings import load_input_map
from client.local_server import LocalServer
from client.renderer.renderer import Renderer

SESSION_MENUS = (WaitingMenu, GameMenu)  # menus that keep a session (and a hosted server) alive

class Game:
    def __init__(self):
        self.renderer = Renderer.get_instance()
        self.renderer.init_display(WINDOW_SIZE)
        self.running = False
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.QUIT, self.handle_quit)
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

        self.next_menu: Menu | None = None
        self.current_menu = self.create_main_menu()

    def run(self):
        self.running = True
        try:
            while self.running:
                self.event_manager.handle_events()
                if not self.running:
                    break
                self.switch_menu()
                self.input_handler.update()

                self.update()

                self.renderer.begin_frame((0, 0, 0))
                self.draw()
                self.renderer.end_frame(60)
        finally:
            self.stop_local_server()  # also on a crash, so the server doesn't outlive us

    def change_menu(self, menu: Menu) -> None:
        if self.next_menu is not None:
            self.next_menu.close()  # superseded before it was ever shown
        self.next_menu = menu

    def switch_menu(self) -> None:
        if self.next_menu is None:
            return
        self.current_menu.close()
        if not isinstance(self.next_menu, SESSION_MENUS):
            self.end_session()
        self.current_menu, self.next_menu = self.next_menu, None

    def create_main_menu(self) -> MainMenu:
        return MainMenu(
            self.change_menu,
            self.show_main_menu,
            self.quit_game,
            self.host_game,
        )

    def show_main_menu(self) -> None:
        # Session over: unconsumed network messages must not leak into the next one.
        self.event_manager.discard_pending(EventType.MESSAGE_RECEIVED)
        self.change_menu(self.create_main_menu())

    def quit_game(self) -> None:
        self.running = False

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
        self.show_main_menu()
        return True

    def handle_server_joined(self, event: Event) -> bool:
        menu = event.get("menu")
        if self.next_menu is not None or not isinstance(menu, ServerMenu) or menu is not self.current_menu:
            return True  # stale: that server menu was left meanwhile

        network = menu.transfer_network()
        self.change_menu(
            WaitingMenu(
                menu.player_name,
                network,
                change_menu=self.change_menu,
                show_main_menu=self.show_main_menu,
            )
        )
        return True

    def handle_game_started(self, event: Event) -> bool:
        if self.next_menu is not None or not isinstance(self.current_menu, WaitingMenu):
            return False  # keep pending until the waiting menu is active

        network = self.current_menu.transfer_network()
        player_name = self.current_menu.player_name.decode("utf-8", errors="replace")
        self.change_menu(
            GameMenu(
                player_name,
                network,
                event.get("roles"),
                change_menu=self.change_menu,
                show_main_menu=self.show_main_menu,
            )
        )
        return True

    def handle_game_ended(self, event: Event) -> bool:
        if self.next_menu is not None or not isinstance(self.current_menu, GameMenu):
            return False

        network = self.current_menu.transfer_network()
        player_name = self.current_menu.player_name.decode("utf-8", errors="replace")
        self.change_menu(
            WaitingMenu(
                player_name,
                network,
                event.get("winning_role"),
                change_menu=self.change_menu,
                show_main_menu=self.show_main_menu,
            )
        )
        return True
