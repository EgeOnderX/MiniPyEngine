"""NPCs: a small state machine (idle, chase, attack, dead) over shared physics."""
import math
import random

from OpenGL.GL import glPopMatrix, glPushMatrix, glRotatef, glTranslatef

from Core import GameObject
from Maths.Physics import Physics, move_body
from Renderer import box


class Enemy(GameObject):
    solid = False
    shootable = True
    hp = 50.0
    speed = 2.5
    radius = 0.4
    height = 1.8
    sight = 30.0
    attack_range = 1.6
    damage = 10.0
    cooldown = 1.2
    windup = 0.4
    blood = (0.7, 0.05, 0.05)
    voice = "growl"

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), texture_path=None, **params):
        super().__init__(position, rotation, scale, texture_path, **params)
        self.hp = self.param("hp", self.hp)
        self.max_hp = self.hp
        self.active = not self.param("dormant", 0)
        self.alert = False
        self.timer = 0.0
        self.attack_time = -1.0
        self.vel_y = 0.0
        self.grounded = False
        self.walk = 0.0
        self.pain = 0.0
        self.dead_time = None
        self.detour = 0.0
        self.detour_side = 1
        self.yaw = self.rotation.y
        self.look_timer = 0.0
        self.sees = False

    @property
    def alive(self):
        return self.dead_time is None

    def bounds(self):
        x, y, z = self.position
        r = self.radius
        return (x - r, y, z - r), (x + r, y + self.height, z + r)

    def activate(self, world):
        if not self.active:
            self.active = self.alert = True
            world.burst(self.center(), (0.4, 1.0, 0.5), 30)
            world.sound("teleport", self.center())

    def eyes(self):
        return (self.position.x, self.position.y + self.height * 0.85, self.position.z)

    def on_damage(self, amount, world):
        if not self.alive or not self.active:
            return
        self.hp -= amount
        self.pain = 0.15
        self.alert = True
        if self.hp <= 0:
            self.dead_time = 0.0
            self.shootable = False
            world.kills += 1
            world.sound("die", self.center())
            world.drop(self.params.get("drop"), tuple(self.position))
            world.fire(self)

    def update(self, dt, world):
        if not self.active:
            return
        self.pain = max(0.0, self.pain - dt)
        self.timer = max(0.0, self.timer - dt)
        if self.dead_time is not None:
            self.dead_time += dt
            if not self.grounded:
                self._physics(dt, world, 0, 0)
            return

        p = world.player
        dx, dz = p.x - self.position.x, p.z - self.position.z
        dist = math.hypot(dx, dz)
        self.look_timer -= dt
        if self.look_timer <= 0:  # ray casts are the most expensive query, so do not run one each frame
            self.look_timer = random.uniform(0.1, 0.2)
            self.sees = (not world.notarget and p.alive and dist < self.sight
                         and world.line_of_sight(self.eyes(), p.eye()))
        visible = self.sees
        if not self.alert:
            heard = world.noise > 0 and dist < world.noise and not world.notarget
            if visible or heard:
                self.alert = True
                world.sound(self.voice, self.center())
            else:
                self._physics(dt, world, 0, 0)
                return
        if not p.alive or world.notarget:
            self._physics(dt, world, 0, 0)
            return

        facing = math.degrees(math.atan2(dx, dz))
        self.yaw = facing
        vx = vz = 0.0
        if self.attack_time >= 0:           # winding up: gives the player time to react
            self.attack_time -= dt
            if self.attack_time < 0:
                self.strike(world, dist, visible)
        elif visible and dist <= self.attack_range and self.timer == 0:
            self.attack_time = self.windup
            self.timer = self.cooldown
        elif dist > self.preferred_range() or not visible:
            angle = math.radians(facing + (75 * self.detour_side if self.detour > 0 else 0))
            vx, vz = math.sin(angle) * self.speed, math.cos(angle) * self.speed
            self.walk += dt * self.speed * 3
        self.detour = max(0.0, self.detour - dt)
        if self._physics(dt, world, vx, vz) and self.detour == 0:
            self.detour = 0.8
            self.detour_side = random.choice((-1, 1))

    def preferred_range(self):
        return min(self.attack_range * 0.7, 8.0)

    def _physics(self, dt, world, vx, vz):
        if self.grounded and not vx and not vz and not self.alert:
            return False
        y, self.vel_y = Physics.apply_gravity(self.position.y, self.vel_y, dt)
        delta = (vx * dt, y - self.position.y, vz * dt)
        pos = tuple(self.position)
        boxes = world.solids_near(pos, 3.0 + abs(delta[1]), self)
        new, floor, ceiling, blocked = move_body(pos, delta, self.radius, self.height, boxes, self.grounded)
        self.position.x, self.position.y, self.position.z = new
        self.grounded = floor
        if floor or ceiling:
            self.vel_y = 0.0
        return blocked

    def strike(self, world, dist, visible):
        if visible and dist <= self.attack_range * 1.2 and abs(world.player.y - self.position.y) < 2.0:
            world.player.take_damage(self.damage, world)

    def draw(self):
        if not self.active:
            return
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.yaw, 0, 1, 0)
        if self.dead_time is not None:
            fall = min(1.0, self.dead_time * 3)
            glTranslatef(0, 0.15 * fall, 0)
            glRotatef(-90 * fall, 1, 0, 0)
        self.draw_body(math.sin(self.walk) * 0.25 if self.alive else 0.0)
        glPopMatrix()

    def tint(self, color):
        return (1.0, 0.8, 0.8) if self.pain > 0 else color

    def draw_body(self, swing):
        raise NotImplementedError

    def humanoid(self, swing, skin, shirt, pants):
        skin, shirt, pants = self.tint(skin), self.tint(shirt), self.tint(pants)
        box(-0.16, 0.42, swing * 0.6, 0.22, 0.84, 0.24, pants)
        box(0.16, 0.42, -swing * 0.6, 0.22, 0.84, 0.24, pants)
        box(0, 1.15, 0, 0.62, 0.66, 0.34, shirt)
        box(0, 1.64, 0, 0.32, 0.32, 0.32, skin)


class Crawler(Enemy):
    """Small, fast creature that leaps at the player."""
    hp, speed, radius, height = 20.0, 3.6, 0.35, 0.55
    attack_range, damage, cooldown, windup = 3.5, 8.0, 1.6, 0.35
    blood, voice = (0.5, 0.9, 0.2), "chirp"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.leap = 0.0
        self.bitten = True

    def preferred_range(self):
        return 2.0

    def strike(self, world, dist, visible):
        self.vel_y, self.leap, self.bitten = 5.0, 0.55, False
        self.grounded = False
        world.sound("chirp", self.center())

    def update(self, dt, world):
        super().update(dt, world)
        if self.leap <= 0 or not self.alive or not self.active:
            return
        self.leap -= dt
        p = world.player
        dx, dz = p.x - self.position.x, p.z - self.position.z
        dist = math.hypot(dx, dz)
        if not self.bitten and dist < 0.9 and -1.0 < self.position.y - p.y < 1.9:
            p.take_damage(self.damage, world)
            self.bitten = True
        elif dist > 0.8:
            self._physics(dt, world, dx / dist * 4.5, dz / dist * 4.5)

    def draw_body(self, swing):
        body = self.tint((0.78, 0.66, 0.38))
        box(0, 0.3, 0, 0.55, 0.28, 0.6, body)
        box(0, 0.38, 0.32, 0.3, 0.22, 0.2, self.tint((0.6, 0.25, 0.3)))
        for i, x in enumerate((-0.34, 0.34)):
            for j, z in enumerate((-0.2, 0.2)):
                lift = swing * (0.4 if (i + j) % 2 else -0.4)
                box(x, 0.14 + lift, z, 0.12, 0.28, 0.12, body)


class Infected(Enemy):
    hp, speed, attack_range, damage = 60.0, 2.1, 1.6, 14.0

    def draw_body(self, swing):
        self.humanoid(swing, (0.55, 0.7, 0.4), (0.8, 0.8, 0.75), (0.25, 0.25, 0.32))
        reach = 0.55 if self.attack_time >= 0 else 0.35
        for x in (-0.42, 0.42):
            box(x, 1.3, reach, 0.16, 0.16, 0.7, self.tint((0.55, 0.7, 0.4)))
        box(0, 1.15, 0.18, 0.2, 0.3, 0.04, (0.5, 0.05, 0.05))


class Soldier(Enemy):
    hp, speed, sight, attack_range = 80.0, 2.8, 45.0, 28.0
    damage, cooldown, windup, voice = 8.0, 1.1, 0.45, "radio"

    def preferred_range(self):
        return 11.0

    def strike(self, world, dist, visible):
        world.sound("enemy_shot", self.center())
        muzzle = (self.position.x, self.position.y + 1.3, self.position.z)
        world.tracer(muzzle, world.player.chest(), (1.0, 0.6, 0.2))
        if visible and random.random() < max(0.25, 0.85 - dist / 40.0):
            world.player.take_damage(self.damage, world)

    def draw_body(self, swing):
        self.humanoid(swing, (0.85, 0.65, 0.5), (0.28, 0.36, 0.22), (0.2, 0.26, 0.17))
        box(0, 1.82, 0, 0.4, 0.16, 0.4, self.tint((0.2, 0.25, 0.15)))
        box(0.2, 1.22, 0.38, 0.1, 0.14, 0.8, (0.08, 0.08, 0.08))
        if self.attack_time >= 0:  # visible warning before the shot
            box(0.2, 1.22, 0.82, 0.14, 0.14, 0.14, (1.0, 0.8, 0.1))


class Turret(Soldier):
    """Fixed sentry gun."""
    hp, speed, attack_range, damage = 60.0, 0.0, 22.0, 5.0
    cooldown, windup, height, radius = 0.45, 0.25, 1.2, 0.4
    blood, voice = (1.0, 0.8, 0.2), "button"

    def draw_body(self, swing):
        box(0, 0.35, 0, 0.3, 0.7, 0.3, (0.25, 0.25, 0.3))
        box(0, 0.9, 0, 0.55, 0.4, 0.55, self.tint((0.45, 0.48, 0.52)))
        box(0, 0.9, 0.48, 0.14, 0.14, 0.5, (0.1, 0.1, 0.1))
        box(0, 1.14, 0, 0.12, 0.08, 0.12, (1, 0.1, 0.1) if self.alert and self.alive else (0.1, 0.8, 0.2))


class Boss(Enemy):
    """Big mutant: throws energy balls, stomps up close, gets faster when hurt."""
    hp, speed, radius, height = 900.0, 1.8, 0.9, 3.4
    sight, attack_range, damage, cooldown, windup = 60.0, 35.0, 16.0, 2.2, 0.7
    blood, voice = (0.6, 0.2, 0.9), "roar"

    def preferred_range(self):
        return 5.0

    def strike(self, world, dist, visible):
        if dist < 4.0:
            world.sound("explode", self.center())
            world.shake = max(world.shake, 0.6)
            if abs(world.player.y - self.position.y) < 0.6:  # jumping dodges the stomp
                world.player.take_damage(self.damage * 1.6, world)
            return
        start = (self.position.x, self.position.y + 2.4, self.position.z)
        rage = self.hp < self.max_hp * 0.5
        for spread in ((-9, 0, 9) if rage else (0,)):
            world.fireball(start, world.player.chest(), self.damage, spread)

    def update(self, dt, world):
        if self.alive and self.hp < self.max_hp * 0.5:
            self.speed, self.cooldown = 2.8, 1.6
        super().update(dt, world)

    def draw_body(self, swing):
        flesh = self.tint((0.45, 0.2, 0.55))
        dark = self.tint((0.25, 0.1, 0.32))
        box(-0.45, 0.6, swing, 0.5, 1.2, 0.55, dark)
        box(0.45, 0.6, -swing, 0.5, 1.2, 0.55, dark)
        box(0, 1.95, 0, 1.6, 1.5, 1.0, flesh)
        box(0, 3.0, 0.2, 0.7, 0.65, 0.7, dark)
        for x in (-0.18, 0.18):
            box(x, 3.08, 0.57, 0.14, 0.1, 0.04, (1.0, 0.9, 0.1))
        glow = (1.0, 1.0, 0.3) if self.attack_time >= 0 else (0.3, 1.0, 0.6)
        box(0, 1.95, 0.52, 0.45, 0.45, 0.06, glow)
        for x in (-1.05, 1.05):
            box(x, 1.7, 0.15 if self.attack_time >= 0 else 0, 0.4, 1.7, 0.45, flesh)
