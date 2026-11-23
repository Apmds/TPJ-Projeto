import pygame
from controller import PlayerController
from player import Player

pygame.init()
screen = pygame.display.set_mode((1000, 800))
clock = pygame.time.Clock()

player = Player()
controller = PlayerController(player)

running = True
while running:
    dt = clock.tick(60) / 1000

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    controller.update()
    player.update(dt)

    screen.fill((30, 30, 60))
    player.draw(screen)
    pygame.display.flip()

pygame.quit()