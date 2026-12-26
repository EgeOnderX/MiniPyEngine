import math

from OpenGL.GL import glPopMatrix, glPushMatrix, glRotatef, glTranslatef

from Core import GameObject
from Renderer import box


class Pickup(GameObject):
    """Floating item collected by touching it."""
    solid = False

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.age = 0.0

    def update(self, dt, world):
        self.age += dt
        p = world.player
        dx, dz = p.x - self.position.x, p.z - self.position.z
        if dx * dx + dz * dz < 0.9 and -0.6 < self.position.y - p.y < 2.0:
            if self.collect(world):
                self.enabled = False
                world.sound("pickup")
                world.notify(self.message(world.tr))

    def collect(self, world):
        return False

    def message(self, tr):
        return ""

    def draw(self):
        glPushMatrix()
        glTranslatef(self.position.x, self.position.y + 0.3 + math.sin(self.age * 3) * 0.06, self.position.z)
        glRotatef(self.age * 90, 0, 1, 0)
        self.draw_item()
        glPopMatrix()

    def draw_item(self):
        box(0, 0, 0, 0.3, 0.3, 0.3, (1, 1, 1))


class Health(Pickup):
    def collect(self, world):
        return world.player.heal(self.param("amount", 25))

    def message(self, tr):
        return f"+{self.param('amount', 25)} {tr('health')}"

    def draw_item(self):
        box(0, 0, 0, 0.45, 0.35, 0.25, (0.95, 0.95, 0.95))
        box(0, 0, 0, 0.3, 0.09, 0.27, (0.9, 0.1, 0.1))
        box(0, 0, 0, 0.09, 0.26, 0.27, (0.9, 0.1, 0.1))


class Armor(Pickup):
    def collect(self, world):
        return world.player.give_armor(self.param("amount", 25))

    def message(self, tr):
        return f"+{self.param('amount', 25)} {tr('armor')}"

    def draw_item(self):
        box(0, 0, 0, 0.4, 0.45, 0.18, (0.15, 0.45, 0.9))
        box(0, 0.05, 0, 0.2, 0.2, 0.2, (0.9, 0.8, 0.2))


class Keycard(Pickup):
    COLORS = {"blue": (0.2, 0.4, 1.0), "red": (1.0, 0.2, 0.2), "yellow": (1.0, 0.85, 0.1)}

    def collect(self, world):
        world.player.keys.add(self.params.get("color", "blue"))
        return True

    def message(self, tr):
        return tr("got_card_" + self.params.get("color", "blue"))

    def draw_item(self):
        box(0, 0, 0, 0.4, 0.26, 0.04, self.COLORS.get(self.params.get("color", "blue"), (1, 1, 1)))
        box(0, -0.05, 0, 0.3, 0.05, 0.05, (0.1, 0.1, 0.1))


class Weapon(Pickup):
    """name=wrench|pistol|shotgun|rifle|sniper"""

    def collect(self, world):
        return world.player.give_weapon(self.params.get("name", "pistol"))

    def message(self, tr):
        return tr("weapon_" + self.params.get("name", "pistol"))

    def draw_item(self):
        from Objects.Default.Weapons import draw_weapon_model
        draw_weapon_model(self.params.get("name", "pistol"))


def create_drop(kind, position):
    """Item for drop=health|armor|pistol|shell|rifle|sniper|card_<color>|weapon_<name>."""
    from Objects.Ammo.Ammo import Ammo
    if kind == "health":
        return Health(position)
    if kind == "armor":
        return Armor(position)
    if kind.startswith("card_"):
        return Keycard(position, color=kind[5:])
    if kind.startswith("weapon_"):
        return Weapon(position, name=kind[7:])
    if kind in ("pistol", "shell", "rifle", "sniper"):
        return Ammo(position, type=kind)
    return None
