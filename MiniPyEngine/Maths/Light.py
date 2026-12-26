from OpenGL.GL import *


class Light:
    """A point light. Both render modes read it through the fixed OpenGL light slots."""

    def __init__(self, position=(5.0, 10.0, 5.0), color=(1.0, 0.95, 0.85), radius=12.0):
        self.position = tuple(position[:3])
        self.color = tuple(color[:3])
        self.radius = max(1.0, radius)

    def apply(self, slot, intensity=1.0):
        light = GL_LIGHT0 + slot
        color = [c * intensity for c in self.color] + [1.0]
        glEnable(light)
        glLightfv(light, GL_POSITION, [*self.position, 1.0])
        glLightfv(light, GL_AMBIENT, [0.0, 0.0, 0.0, 1.0])
        glLightfv(light, GL_DIFFUSE, color)
        glLightf(light, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(light, GL_LINEAR_ATTENUATION, 0.0)
        glLightf(light, GL_QUADRATIC_ATTENUATION, 12.0 / (self.radius * self.radius))
