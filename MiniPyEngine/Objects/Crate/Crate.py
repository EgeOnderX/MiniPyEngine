import os

from Core import GameObject
from MapLoader import OBJModel
from Renderer import box

_DIR = os.path.dirname(os.path.abspath(__file__))


class Crate(GameObject):
    """Wooden crate. With hp=N it can be smashed; drop=health|ammo leaves an item."""
    static = True

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.model = OBJModel.cached(os.path.join(_DIR, "Crate.obj"),
                                     texture_path or os.path.join(_DIR, "Crate.png"))
        self.hp = self.param("hp", 0.0)
        if self.hp > 0:  # breakable crates cannot be baked into the level display list
            self.static, self.shootable = False, True

    def local_bounds(self):
        return self.model.bounds

    def draw_local(self):
        if self.model.gl_list:
            self.model.draw()
        else:
            box(0, 1, 0, 2, 2, 2, (0.6, 0.45, 0.25))

    def on_damage(self, amount, world):
        if not self.shootable or not self.enabled:
            return
        self.hp -= amount
        if self.hp <= 0:
            self.enabled = False
            x, y, z = self.center()
            world.burst((x, y, z), (0.6, 0.45, 0.25), 18)
            world.sound("break", (x, y, z))
            world.drop(self.params.get("drop"), (x, self.position.y, z))
