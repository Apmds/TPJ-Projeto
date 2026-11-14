from menus.main_menu import MainMenu
import pygame
from client.event_manager import Event, EventManager, EventType

class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((1280, 720))
        self.clock = pygame.time.Clock()
        self.running = False
        self.event_manager = EventManager.get_instance()
        self.event_manager.register_handler(EventType.QUIT, self.handle_quit)
        self.event_manager.register_handler(EventType.BUTTON_CLICK, self.handle_button_click)

        self.current_menu = MainMenu()

    def run(self):
        self.running = True
        while self.running:
            self.event_manager.handle_events()

            self.update()

            # RENDER YOUR GAME HERE
            self.draw()

            # flip() the display to put your work on screen
            pygame.display.flip()

            self.clock.tick(60)  # limits FPS to 60

    def update(self):
        self.current_menu.update()

    def draw(self):
        self.current_menu.draw(self.screen)

    def handle_quit(self, event: Event) -> None:
        self.running = False

    def handle_button_click(self, event: Event) -> None:
        button = event.get("button")
        if button is not None and button.text == "Quit":
            self.running = False

