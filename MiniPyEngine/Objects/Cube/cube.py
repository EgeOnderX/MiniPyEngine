from Core import GameObject
from Renderer import box


class Cube(GameObject):
    static = True

    def draw_local(self):
        box(0, 0, 0, 1, 1, 1, (0.7, 0.7, 0.7))
