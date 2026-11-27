import pygame
import sys

from client.game import Game

def main():
    pygame.init()
    player_name = sys.argv[1] if len(sys.argv) > 1 else "Player"
    game = Game(player_name)
    game.run()

    pygame.quit()



if __name__ == "__main__":
    main()
