class PropData:
    def __init__(self, x, y, width, height):
        if width <= 0 or height <= 0:
            raise ValueError("prop dimensions must be greater than zero")

        self.x = x
        self.y = y
        self.width = width
        self.height = height
