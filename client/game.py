from menus.main_menu import MainMenu
from menus.game_menu import GameMenu
import pygame
from client.event_manager import Event, EventManager, EventType

class Game:
    def __init__(self, player_name="Player"):
        self.screen = pygame.display.set_mode((1280, 720))
        self.player_name = player_name
        self.clock = pygame.time.Clock()
        self.running = False
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.QUIT, self.handle_quit)
        self.event_manager.register_handler(EventType.BUTTON_CLICK, self.handle_button_click)
        self.event_manager.register_handler(
            EventType.CONNECTION_FAILED, self.handle_connection_failed
        )

        self.current_menu = MainMenu()

    def run(self):
        self.running = True
        while self.running:
            self.event_manager.handle_events()

            self.update()

            self.draw()

            pygame.display.flip()

            self.clock.tick(60)

    def change_menu(self, menu):
        self.current_menu.close()
        self.current_menu = menu

    def update(self):
        self.current_menu.update()

    def draw(self):
        self.current_menu.draw(self.screen)

    def handle_quit(self, event: Event) -> None:
        if isinstance(self.current_menu, GameMenu):
            self.current_menu.leave()
        self.running = False

    def handle_connection_failed(self, event: Event) -> None:
        if isinstance(self.current_menu, GameMenu):
            self.current_menu.disconnect()
        self.change_menu(MainMenu())

    def handle_button_click(self, event: Event) -> None:
        button = event.get("button")
        if button is None:
            return
        
        if button.text == "Quit":
            self.running = False
        if button.text == "Play":
            self.change_menu(GameMenu(self.player_name))
        if button.text == "Back":
            if isinstance(self.current_menu, GameMenu):
                self.current_menu.leave()
            self.change_menu(MainMenu())

