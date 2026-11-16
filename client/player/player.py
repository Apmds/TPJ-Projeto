import pygame

class Player:
    def __init__(self, x=320, y=240, r=240, g=240, b=240):
        self.pos = pygame.Vector2(x, y)
        self.move_dir = pygame.Vector2()
        self.speed = 250 
        self.radius = 20
        self.color = (r, g, b)

    def update(self, dt):
        if self.move_dir:
            self.pos += self.move_dir.normalize() * self.speed * dt

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, self.pos, self.radius)