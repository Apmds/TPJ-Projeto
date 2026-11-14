import pygame
import socket

from game import Game

def main():
    HOST = '127.0.0.1'
    PORT = 50007
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        s.sendall(b'Hello, world')
        s.close()


    pygame.init()
    game = Game()
    game.run()

    pygame.quit()



if __name__ == "__main__":
    main()
