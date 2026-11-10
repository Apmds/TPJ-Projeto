from menus.main_menu import MainMenu
import pygame

class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((1280, 720))
        self.clock = pygame.time.Clock()
        self.running = False

        self.current_menu = MainMenu()

    def run(self):
        self.running = True
        while self.running:
            # poll for events
            # pygame.QUIT event means the user clicked X to close your window
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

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

