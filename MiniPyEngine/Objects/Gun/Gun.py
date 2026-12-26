import os

from OpenGL.GL import glScalef

from MapLoader import OBJModel
from Objects.Game.Pickups import Weapon

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Gun.obj")


def gun_model():
    return OBJModel.cached(MODEL_PATH, os.path.join(os.path.dirname(MODEL_PATH), "Gun.png"))


class Gun(Weapon):
    """The revolver lying in the world; picking it up gives the pistol."""

    def draw_item(self):
        glScalef(1.2, 1.2, 1.2)
        gun_model().draw()
