import os

from OpenGL.GL import glPopMatrix, glPushMatrix, glScalef, glTranslatef

from MapLoader import OBJModel
from Objects.Game.Pickups import Pickup

_DIR = os.path.dirname(os.path.abspath(__file__))


class Ammo(Pickup):
    """Ammo box. type=pistol|shell|rifle|sniper, amount=N."""

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.kind = params.get("type", "pistol")
        self.amount = self.param("amount", {"pistol": 24, "shell": 8, "rifle": 60, "sniper": 5}.get(self.kind, 24))

    def collect(self, world):
        return world.player.give_ammo(self.kind, self.amount)

    def message(self, tr):
        return f"+{self.amount} {tr('ammo_' + self.kind)}"

    def draw_item(self):
        model = OBJModel.cached(os.path.join(_DIR, "Ammo.obj"), os.path.join(_DIR, "Ammo.jpg"))
        for offset in (-0.14, 0.0, 0.14):
            glPushMatrix()
            glTranslatef(offset, 0.0, 0.0)
            glScalef(0.075, 0.075, 0.075)
            model.draw()
            glPopMatrix()
