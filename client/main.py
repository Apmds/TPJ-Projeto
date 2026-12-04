import sys

from client.game import Game
from client.renderer import Renderer

def main():
    renderer = Renderer.get_instance()
    renderer.init()
    player_name = sys.argv[1] if len(sys.argv) > 1 else "Player"
    game = Game(player_name)
    if "--sandbox" in sys.argv:  # REMOVE
        from client.menus.sandbox_menu import SandboxMenu  # REMOVE
        game.change_menu(SandboxMenu(player_name))  # REMOVE
    game.run()

    renderer.quit()



if __name__ == "__main__":
    main()
