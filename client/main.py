from client.game import Game
from client.renderer.renderer import Renderer

def main():
    renderer = Renderer.get_instance()
    renderer.init()
    game = Game()
    game.run()

    renderer.quit()

if __name__ == "__main__":
    main()
