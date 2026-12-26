from OpenGL.GL import glPopMatrix, glPushMatrix, glRotatef, glTranslatef

from Core import GameObject
from Renderer import load_texture, textured_box


class TexturedCube(GameObject):
    static = True
    default_texture = None
    tile = 2.0

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path or self.default_texture, **params)
        self.tile = self.param("tile", self.tile)

    def draw(self):
        # Vertices are already scaled, so the texture repeats instead of stretching.
        half = [abs(s) / 2 for s in self.scale]
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.rotation.y, 0, 1, 0)
        textured_box([-h for h in half], half, load_texture(self.texture_path), self.tile)
        glPopMatrix()
