import sys

from client.game import Game
from client.renderer import Renderer

def main():
    renderer = Renderer.get_instance()
    renderer.init()
    player_name = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "--sandbox" else ""
    game = Game(player_name)
    if "--sandbox" in sys.argv:
        from client.menus.sandbox_menu import SandboxMenu
        game.change_menu(SandboxMenu(player_name))
    game.run()

    renderer.quit()



if __name__ == "__main__":
    main()
