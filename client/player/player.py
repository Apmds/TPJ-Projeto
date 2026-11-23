import pygame

class Player:
    def __init__(self, x=320, y=240, r=240, g=240, b=240):
        self.pos = pygame.Vector2(x, y)
        self.move_dir = pygame.Vector2()
        self.base_speed = 250
        self.max_speed = 500 
        self.acceleration = 100  # Speed increase per second
        self.current_speed = self.base_speed
        self.radius = 20
        self.color = (r, g, b)

    def update(self, dt):
        if self.move_dir:
            if self.current_speed < self.max_speed:
                self.current_speed += self.acceleration * dt  # Increase speed over time
            self.pos += self.move_dir.normalize() * self.current_speed * dt
        else:
            self.current_speed = self.base_speed  # Reset speed when not moving

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, self.pos, self.radius)