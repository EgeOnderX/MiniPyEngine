"""Weapon table and the box-built first person models."""
from dataclasses import dataclass

from OpenGL.GL import glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from Renderer import box


@dataclass(frozen=True)
class WeaponSpec:
    ammo: str           # ammo pool, "" for melee
    damage: float
    delay: float        # seconds between shots
    clip: int = 0
    pellets: int = 1
    spread: float = 0.0  # degrees
    reload: float = 0.0
    automatic: bool = False
    range: float = 200.0
    noise: float = 30.0  # how far enemies hear it
    recoil: float = 0.0


WEAPONS = {
    "wrench": WeaponSpec("", 30, 0.45, range=2.4, noise=5),
    "pistol": WeaponSpec("pistol", 20, 0.28, clip=12, spread=0.6, reload=1.1, recoil=1.2),
    "shotgun": WeaponSpec("shell", 11, 0.85, clip=6, pellets=9, spread=4.5, reload=1.8, range=60, recoil=4.0),
    "rifle": WeaponSpec("rifle", 16, 0.1, clip=30, spread=1.6, reload=1.6, automatic=True, recoil=0.6),
    "sniper": WeaponSpec("sniper", 130, 1.3, clip=5, reload=2.2, range=400, noise=45, recoil=5.0),
}
ORDER = tuple(WEAPONS)
MAX_AMMO = {"pistol": 120, "shell": 40, "rifle": 180, "sniper": 20}

_DARK, _STEEL, _WOOD = (0.12, 0.12, 0.13), (0.45, 0.47, 0.5), (0.45, 0.28, 0.14)


def draw_weapon_model(name):
    """Model pointing towards -z, roughly 0.6 units long."""
    if name == "wrench":
        box(0, 0, 0, 0.06, 0.06, 0.55, (0.7, 0.12, 0.1))
        box(0, 0.02, -0.3, 0.09, 0.18, 0.09, _STEEL)
        box(0, 0.1, -0.36, 0.09, 0.05, 0.14, _STEEL)
    elif name == "pistol":
        from Objects.Gun.Gun import gun_model
        glPushMatrix()
        glRotatef(-90, 0, 1, 0)
        glScalef(0.9, 0.9, 0.9)
        gun_model().draw()
        glPopMatrix()
    elif name == "shotgun":
        box(0, 0.03, -0.2, 0.08, 0.08, 0.6, _DARK)
        box(0, -0.06, -0.22, 0.09, 0.07, 0.24, _WOOD)
        box(0, -0.02, 0.18, 0.11, 0.15, 0.3, _WOOD)
    elif name == "rifle":
        box(0, 0, 0, 0.1, 0.13, 0.5, _STEEL)
        box(0, 0.02, -0.38, 0.05, 0.05, 0.3, _DARK)
        box(0, -0.15, -0.06, 0.07, 0.2, 0.1, _DARK)
        box(0, -0.03, 0.3, 0.08, 0.12, 0.14, _DARK)
    elif name == "sniper":
        box(0, 0, 0.05, 0.08, 0.11, 0.55, (0.2, 0.26, 0.18))
        box(0, 0.01, -0.45, 0.04, 0.04, 0.5, _DARK)
        box(0, 0.11, -0.02, 0.07, 0.07, 0.28, _DARK)


def draw_view_model(name, bob, kick, lowered):
    glPushMatrix()
    glTranslatef(0.26 + bob[0], -0.24 + bob[1] - lowered * 0.35, -0.62 + kick * 0.09)
    glRotatef(kick * 9, 1, 0, 0)
    if name == "wrench":
        glTranslatef(0.04, -0.02, 0)
        glScalef(0.75, 0.75, 0.75)
        glRotatef(35 - kick * 90, 1, 0, 0)
    else:
        glRotatef(3, 0, 1, 0)
    draw_weapon_model(name)
    glPopMatrix()
