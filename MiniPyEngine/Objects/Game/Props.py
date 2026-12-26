from Objects.TexturedCube.TexturedCube import TexturedCube
from Core import GameObject
from Renderer import box


class Block(TexturedCube):
    """General building block for level geometry; uses a generated texture by default."""
    default_texture = "@concrete"


class Barrel(GameObject):
    """Explosive barrel: shoot it to hurt everything nearby."""
    shootable = True

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.hp = self.param("hp", 20.0)

    def local_bounds(self):
        return (-0.4, 0.0, -0.4), (0.4, 1.1, 0.4)

    def draw_local(self):
        box(0, 0.55, 0, 0.7, 1.1, 0.5, (0.65, 0.12, 0.1))
        box(0, 0.55, 0, 0.5, 1.1, 0.7, (0.65, 0.12, 0.1))
        for y in (0.25, 0.85):
            box(0, y, 0, 0.76, 0.1, 0.56, (0.9, 0.7, 0.1))
            box(0, y, 0, 0.56, 0.1, 0.76, (0.9, 0.7, 0.1))

    def on_damage(self, amount, world):
        if not self.enabled:
            return
        self.hp -= amount
        if self.hp <= 0:
            self.enabled = False
            world.explode(self.center(), radius=self.param("radius", 4.5), damage=self.param("damage", 110.0))
