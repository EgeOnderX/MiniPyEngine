"""Doors, buttons, triggers, damage zones and level exits."""
import math

from OpenGL.GL import glPopMatrix, glPushMatrix, glTranslatef

from Core import GameObject
from Maths.Collision import overlaps
from Renderer import box, load_texture, textured_box


class Door(GameObject):
    """Slides upward. key=blue needs a card, locked=1 opens only by button/trigger."""
    usable = True

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path or "@metal", **params)
        self.open_amount = 0.0
        self.opening = False
        self.closed_y = self.position.y

    def use(self, world):
        if self.opening:
            return
        key = self.params.get("key")
        if key and key not in world.player.keys:
            world.notify(world.tr("need_card_" + key))
            world.sound("denied")
        elif self.param("locked", 0):
            world.notify(world.tr("locked"))
            world.sound("denied")
        else:
            self.activate(world)

    def activate(self, world):
        if not self.opening:
            self.opening = True
            world.sound("door", self.center())

    def update(self, dt, world):
        if self.opening and self.open_amount < 1.0:
            self.open_amount = min(1.0, self.open_amount + dt * 1.2)
            self.position.y = self.closed_y + self.open_amount * self.scale.y * 0.96

    def draw(self):
        lo, hi = self.bounds()
        textured_box(lo, hi, load_texture(self.texture_path), 1.5)
        color = {"blue": (0.2, 0.4, 1.0), "red": (1.0, 0.2, 0.2), "yellow": (1.0, 0.85, 0.1)}.get(
            self.params.get("key"), (0.9, 0.7, 0.1))
        cx, cy, cz = self.center()
        sx, sz = hi[0] - lo[0], hi[2] - lo[2]
        box(cx, cy, cz, sx * 1.02 if sx > sz else sx + 0.04, 0.18, sz * 1.02 if sz >= sx else sz + 0.04, color)


class Button(GameObject):
    """Use it to activate every object whose id is in target=a|b."""
    usable = True

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.pressed = False

    def local_bounds(self):
        return (-0.3, -0.3, -0.3), (0.3, 0.3, 0.3)

    def use(self, world):
        if self.pressed:
            return
        self.pressed = True
        world.sound("button", self.center())
        world.fire(self)

    def draw_local(self):
        box(0, 0, 0, 0.5, 0.5, 0.2, (0.25, 0.25, 0.28))
        box(0, 0, 0, 0.26, 0.26, 0.28, (0.2, 0.9, 0.3) if self.pressed else (0.9, 0.2, 0.15))


class Trigger(GameObject):
    """Invisible volume (position/scale). Fires once when the player walks in.

    target=ids  msg=key  objective=key  event=disaster  delay=seconds
    """
    solid = False

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.waiting = None

    def update(self, dt, world):
        if self.waiting is None and not self.param("manual", 0) and overlaps(self.bounds(), world.player.box()):
            self.activate(world)
        if self.waiting is not None:
            self.waiting -= dt
            if self.waiting <= 0:
                self.enabled = False
                world.fire(self)

    def activate(self, world):
        if self.waiting is None:
            self.waiting = self.param("delay", 0.0)

    def draw(self):
        pass


class Hazard(GameObject):
    """Toxic pool / fire: hurts while the player stands in it. dps=N"""
    solid = False

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path or "@toxic", **params)
        self.age = 0.0
        self.tick = 0.0

    def update(self, dt, world):
        self.age += dt
        self.tick = max(0.0, self.tick - dt)
        if self.tick == 0.0 and overlaps(self.bounds(), world.player.box()):
            self.tick = 0.5
            world.player.take_damage(self.param("dps", 20.0) * 0.5, world, ignore_armor=True)

    def draw(self):
        lo, hi = self.bounds()
        wave = math.sin(self.age * 2) * 0.02
        textured_box(lo, (hi[0], hi[1] + wave, hi[2]), load_texture(self.texture_path), 2.0)


class Exit(GameObject):
    """Level end. next=Maps/name.mpf, or empty to finish the game."""
    solid = False

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.age = 0.0

    def update(self, dt, world):
        self.age += dt
        if overlaps(self.bounds(), world.player.box()):
            world.finish(self.params.get("next", ""))

    def draw(self):
        glPushMatrix()
        glTranslatef(*self.position)
        sx, sy, sz = self.scale
        for i in range(3):
            y = ((self.age * 0.5 + i / 3.0) % 1.0 - 0.5) * sy
            for dx, dz, w, d in ((0, -sz / 2, sx, .08), (0, sz / 2, sx, .08), (-sx / 2, 0, .08, sz), (sx / 2, 0, .08, sz)):
                box(dx, y, dz, w, 0.08, d, (0.2, 1.0, 0.5))
        glPopMatrix()
