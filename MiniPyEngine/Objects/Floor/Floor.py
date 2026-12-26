from Objects.TexturedCube.TexturedCube import TexturedCube
from Renderer import load_texture, textured_box


class Floor(TexturedCube):
    """A slab whose top surface is at position.y."""
    default_texture = "Objects/Floor/Floor.png"
    tile = 10.0

    def local_bounds(self):
        thickness = 0.5 / max(abs(self.scale.y), 1e-6)
        return (-0.5, -thickness, -0.5), (0.5, 0.0, 0.5)

    def draw(self):
        lo, hi = self.bounds()
        textured_box(lo, hi, load_texture(self.texture_path), self.tile)
