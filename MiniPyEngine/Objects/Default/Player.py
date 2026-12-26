"""First person player: movement, health, inventory and hitscan weapons."""
import math
import random

from OpenGL.GL import glRotatef, glTranslatef

from Maths.Physics import Physics, body_box, move_body
from Maths.Collision import overlaps
from Objects.Default.Weapons import MAX_AMMO, ORDER, WEAPONS


class Player:
    def __init__(self, settings, bindings, position=(0.0, 0.0, 5.0), yaw=0.0):
        self.x, self.y, self.z = (float(v) for v in position)  # feet
        self.yaw, self.pitch = yaw, 0.0
        self.bindings = bindings

        def cfg(section, key, fallback):
            return settings.get(section, key, float(fallback))

        self.speed = cfg("PLAYER", "walk_speed", 5.0)
        self.run_speed = cfg("PLAYER", "run_speed", 8.5)
        self.crouch_speed = cfg("PLAYER", "crouch_speed", 2.5)
        self.radius = cfg("PLAYER", "radius", 0.35)
        self.stand_height = cfg("PLAYER", "height", 1.8)
        self.crouch_height = cfg("PLAYER", "crouch_height", 1.1)
        self.gravity = cfg("PLAYER", "gravity", -18.0)
        self.jump_force = cfg("PLAYER", "jump_force", 6.8)
        self.max_health = int(cfg("PLAYER", "max_health", 100))
        self.sensitivity = cfg("ENGINE", "sensitivity", 40) / 300.0

        self.hp, self.armor = self.max_health, 0
        self.weapons = ["wrench"]
        self.current = "wrench"
        self.clips = {}
        self.reserve = dict.fromkeys(MAX_AMMO, 0)
        self.keys = set()

        self.height = self.stand_height
        self.eye_height = self.height - 0.15
        self.vel_y = 0.0
        self.is_grounded = False
        self.is_crouching = False
        self.cooldown = 0.0
        self.reloading = 0.0
        self.kick = 0.0
        self.bob = 0.0
        self.damage_flash = 0.0
        self.hit_marker = 0.0
        self.zoomed = False
        self.trigger_released = True
        self.god = self.noclip = self.nojump = self.nocrouch = False

    # ----- state -----
    @property
    def alive(self):
        return self.hp > 0

    @property
    def position(self):
        return (self.x, self.y, self.z)

    @position.setter
    def position(self, value):
        self.x, self.y, self.z = (float(v) for v in value)

    def eye(self):
        return (self.x, self.y + self.eye_height, self.z)

    def chest(self):
        return (self.x, self.y + self.height * 0.65, self.z)

    def box(self):
        return body_box(self.position, self.radius, self.height)

    def forward(self):
        yaw, pitch = math.radians(self.yaw), math.radians(self.pitch)
        return (math.sin(yaw) * math.cos(pitch), -math.sin(pitch), -math.cos(yaw) * math.cos(pitch))

    def snapshot(self):
        return {"hp": self.hp, "armor": self.armor, "weapons": list(self.weapons), "current": self.current,
                "clips": dict(self.clips), "reserve": dict(self.reserve)}

    def restore(self, state):
        if not state:
            return
        try:
            self.hp = max(1, int(state["hp"]))
            self.armor = int(state["armor"])
            self.weapons = [w for w in ORDER if w in state["weapons"]]
            self.current = state["current"] if state["current"] in self.weapons else \
                (self.weapons[-1] if self.weapons else None)
            self.clips = dict(state["clips"])
            self.reserve.update(state["reserve"])
        except (KeyError, TypeError, ValueError) as e:
            print(f"[WARNING] Invalid save data: {e}")

    # ----- items -----
    def heal(self, amount):
        if self.hp >= self.max_health:
            return False
        self.hp = min(self.max_health, self.hp + amount)
        return True

    def give_armor(self, amount):
        if self.armor >= 100:
            return False
        self.armor = min(100, self.armor + amount)
        return True

    def give_ammo(self, kind, amount):
        if kind not in self.reserve or self.reserve[kind] >= MAX_AMMO[kind]:
            return False
        self.reserve[kind] = min(MAX_AMMO[kind], self.reserve[kind] + amount)
        return True

    def give_weapon(self, name):
        if name not in WEAPONS:
            return False
        spec = WEAPONS[name]
        if name in self.weapons:
            return self.give_ammo(spec.ammo, spec.clip) if spec.ammo else False
        self.weapons = [w for w in ORDER if w in self.weapons or w == name]
        if spec.ammo:
            self.clips[name] = spec.clip
            self.give_ammo(spec.ammo, spec.clip)
        self.select(name)
        return True

    def select(self, name):
        if name in self.weapons and name != self.current:
            self.current = name
            self.reloading = 0.0
            self.zoomed = False
            self.cooldown = 0.25

    def cycle(self, step):
        if self.current:
            self.select(self.weapons[(self.weapons.index(self.current) + step) % len(self.weapons)])

    def take_damage(self, amount, world, ignore_armor=False):
        if self.god or not self.alive:
            return
        if not ignore_armor and self.armor > 0:
            absorbed = min(self.armor, amount * 0.6)
            self.armor -= int(round(absorbed))
            amount -= absorbed
        self.hp = max(0, self.hp - max(1, int(round(amount))))
        self.damage_flash = 0.5
        world.sound("hurt")

    # ----- weapons -----
    def reload(self, world):
        if not self.current:
            return
        spec = WEAPONS[self.current]
        if (spec.ammo and not self.reloading and self.reserve[spec.ammo] > 0
                and self.clips.get(self.current, 0) < spec.clip):
            self.reloading = spec.reload
            self.zoomed = False
            world.sound("reload")

    def _finish_reload(self):
        spec = WEAPONS[self.current]
        have = self.clips.get(self.current, 0)
        take = min(spec.clip - have, self.reserve[spec.ammo])
        self.clips[self.current] = have + take
        self.reserve[spec.ammo] -= take

    def fire(self, world):
        if not self.current:
            return
        spec = WEAPONS[self.current]
        if self.cooldown > 0 or self.reloading > 0 or not (spec.automatic or self.trigger_released):
            return
        if spec.ammo:
            if self.clips.get(self.current, 0) <= 0:
                if self.reserve[spec.ammo] > 0:
                    self.reload(world)
                elif self.trigger_released:
                    world.sound("empty")
                return
            self.clips[self.current] -= 1
        self.cooldown = spec.delay
        self.kick = 1.0
        world.sound(self.current)
        world.noise = max(world.noise, spec.noise)

        spread = spec.spread * (0.6 if self.is_crouching else 1.0)
        for _ in range(spec.pellets):
            yaw = math.radians(self.yaw + random.uniform(-spread, spread))
            pitch = math.radians(self.pitch + random.uniform(-spread, spread))
            direction = (math.sin(yaw) * math.cos(pitch), -math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
            world.shoot(self.eye(), direction, spec.range, spec.damage, melee=not spec.ammo)
        self.pitch = max(-89.0, self.pitch - spec.recoil * (0.3 if spec.automatic else 0.5))

    # ----- per frame -----
    def look(self, dx, dy):
        scale = self.sensitivity * (0.3 if self.zoomed else 1.0)
        self.yaw = (self.yaw + dx * scale) % 360.0
        self.pitch = max(-89.0, min(89.0, self.pitch + dy * scale))

    def update(self, dt, world, keys, buttons):
        if self.god:
            self.hp = self.max_health
        self.cooldown = max(0.0, self.cooldown - dt)
        self.kick = max(0.0, self.kick - dt * 6)
        self.damage_flash = max(0.0, self.damage_flash - dt)
        self.hit_marker = max(0.0, self.hit_marker - dt)
        if self.reloading > 0:
            self.reloading -= dt
            if self.reloading <= 0:
                self.reloading = 0.0
                self._finish_reload()

        held = {name: b.held(keys, buttons) for name, b in self.bindings.items()}
        self.zoomed = held["zoom"] and self.current == "sniper" and not self.reloading
        if held["shoot"]:
            self.fire(world)
        self.trigger_released = not held["shoot"]
        self._move(dt, world, held)

    def _move(self, dt, world, held):
        crouch = held["crouch"] and not self.nocrouch
        if crouch:
            self.is_crouching = True
        elif self.is_crouching:
            # Only stand up when there is room above.
            stand = body_box(self.position, self.radius, self.stand_height)
            boxes = world.solids_near(self.position, 3.0, self)
            self.is_crouching = any(overlaps(stand, b) for b in boxes) and not self.noclip
        self.height = self.crouch_height if self.is_crouching else self.stand_height
        self.eye_height += (self.height - 0.15 - self.eye_height) * min(1.0, dt * 12)

        speed = self.crouch_speed if self.is_crouching else (self.run_speed if held["run"] else self.speed)
        yaw = math.radians(self.yaw)
        ahead = held["forward"] - held["backward"]
        side = held["right"] - held["left"]
        length = math.hypot(ahead, side) or 1.0  # diagonal movement is not faster
        mx = (math.sin(yaw) * ahead + math.cos(yaw) * side) / length * speed * dt
        mz = (-math.cos(yaw) * ahead + math.sin(yaw) * side) / length * speed * dt

        if self.noclip:
            rise = (held["jump"] and not self.nojump) - crouch
            self.x, self.y, self.z = self.x + mx, self.y + rise * speed * dt, self.z + mz
            self.vel_y, self.is_grounded = 0.0, False
            return

        if held["jump"] and self.is_grounded and not self.nojump:
            self.vel_y = self.jump_force
            self.is_grounded = False
        new_y, self.vel_y = Physics.apply_gravity(self.y, self.vel_y, dt, self.gravity)
        boxes = world.solids_near(self.position, 4.0, self)
        pos, floor, ceiling, _ = move_body(self.position, (mx, new_y - self.y, mz), self.radius,
                                           self.height, boxes, self.is_grounded and self.vel_y <= 0)
        self.position = pos
        self.is_grounded = floor
        if floor or ceiling:
            self.vel_y = 0.0
        if floor and (mx or mz):
            self.bob += dt * speed * 1.8
        if self.y < -30:  # fell out of the world
            self.hp = 0

    def apply_camera(self, shake=0.0):
        if shake > 0:
            glRotatef(random.uniform(-shake, shake) * 3, 0, 0, 1)
        glRotatef(self.pitch, 1, 0, 0)
        glRotatef(self.yaw, 0, 1, 0)
        x, y, z = self.eye()
        if shake > 0:
            y += random.uniform(-shake, shake) * 0.08
        glTranslatef(-x, -y, -z)
