import pygame

class Button:
    def __init__(self, color: pygame.Color, text: str, position: pygame.Vector2, size: pygame.Vector2):
        self.text = text
        self.color = pygame.Color(color)
        self.rect = pygame.Rect(position.x, position.y, size.x, size.y)

        self.font = pygame.font.Font(size=30)

        self.hover = False
        self.held_down = False


    def draw(self, display: pygame.Surface):
        background_color = pygame.Color(self.color)
        if self.held_down:
            hsla = background_color.hsla
            background_color.hsla = (hsla[0], hsla[1], hsla[2] * 0.6, hsla[3])
        elif self.hover:
            hsla = background_color.hsla
            background_color.hsla = (hsla[0], hsla[1], hsla[2] * 0.8, hsla[3])
        pygame.draw.rect(display, background_color, self.rect)
        

        text_surf = self.font.render(self.text, antialias=True, color=pygame.color.Color(255, 255, 255))
        display.blit(text_surf, self.rect)
    
    def update(self):
        mouse_pos = pygame.mouse.get_pos()

        self.hover = self.rect.collidepoint(mouse_pos[0], mouse_pos[1])

        self.held_down = self.hover and pygame.mouse.get_pressed()[0]

