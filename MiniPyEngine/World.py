"""Runtime state of one level: objects, collision queries, effects and events."""
import math
import random

from OpenGL.GL import *

import Renderer
from Maths.Collision import Ray, overlaps, ray_box
from Maths.Physics import move_body
from Objects.Game.Enemies import Enemy
from Objects.Game.Pickups import create_drop
from Renderer import box


class World:
    def __init__(self, data, player, audio, tr):
        self.data = data
        self.objects = list(data.objects)
        self.player = player
        self.audio = audio
        self.tr = tr
        self.enemies = [o for o in self.objects if isinstance(o, Enemy)]
        self.static_boxes = [o.bounds() for o in self.objects if o.static and o.solid]
        self.movers = [o for o in self.objects if o.solid and not o.static]
        self.noise = 0.0
        self.shake = 0.0
        self.alarm = False
        self.notarget = False
        self.kills = 0
        self.messages = []          # [text, seconds left]
        self.objective = data.objective
        self.next_map = None
        self.tracers = []
        self.particles = []
        self.fireballs = []
        self.static_list = None

    # ----- queries -----
    def solids_near(self, pos, reach, ignore=None):
        x, y, z = pos
        found = []
        for lo, hi in self.static_boxes:
            if (lo[0] <= x + reach and hi[0] >= x - reach and lo[2] <= z + reach and hi[2] >= z - reach
                    and lo[1] <= y + reach + 2 and hi[1] >= y - reach):
                found.append((lo, hi))
        for obj in self.movers:
            if obj.enabled and obj is not ignore:
                found.append(obj.bounds())
        return found

    def raycast(self, origin, direction, max_dist, include_enemies=True):
        """Returns (distance, object or None) of the first thing the ray hits."""
        ray = Ray(origin, direction)
        best, target = max_dist, None
        for b in self.static_boxes:
            t = ray_box(ray, b)
            if t is not None and t < best:
                best, target = t, None
        candidates = self.movers + [e for e in self.enemies if include_enemies and e.alive and e.active]
        for obj in candidates:
            if obj.enabled:
                t = ray_box(ray, obj.bounds())
                if t is not None and t < best:
                    best, target = t, obj
        return best, target

    def line_of_sight(self, a, b):
        direction = [q - p for p, q in zip(a, b)]
        dist = math.sqrt(sum(d * d for d in direction))
        ray = Ray(a, direction)
        for bounds in self.static_boxes:
            t = ray_box(ray, bounds)
            if t is not None and t < dist:
                return False
        for obj in self.movers:
            if obj.enabled and obj.__class__.__name__ == "Door":
                t = ray_box(ray, obj.bounds())
                if t is not None and t < dist:
                    return False
        return True

    # ----- actions used by objects -----
    def sound(self, name, pos=None):
        self.audio.play(name, 0.0 if pos is None else math.dist(pos, self.player.position))

    def notify(self, text, seconds=3.5):
        if text:
            self.messages = [m for m in self.messages if m[0] != text][-3:] + [[text, seconds]]

    def fire(self, source):
        """Runs the msg/objective/event/target parameters of an object."""
        params = source.params
        if "msg" in params:
            self.notify(self.tr(params["msg"]), 6.0)
        if "objective" in params:
            self.objective = params["objective"]
        if params.get("event") == "disaster":
            self.alarm = True
            self.shake = 1.5
            self.sound("explode")
            self.burst((source.position.x, source.position.y + 1, source.position.z), (0.3, 1.0, 0.6), 80)
        ids = set(filter(None, params.get("target", "").split("|")))
        if ids:
            for obj in self.objects:
                if obj.id in ids and obj.enabled:
                    obj.activate(self)

    def shoot(self, origin, direction, max_dist, damage, melee=False):
        dist, target = self.raycast(origin, direction, max_dist)
        point = tuple(o + d * dist for o, d in zip(origin, direction))
        if not melee:
            start = tuple(o + d * 0.8 for o, d in zip(origin, direction))
            self.tracer((start[0], start[1] - 0.12, start[2]), point, (1.0, 0.9, 0.4))
        if target is not None and target.shootable:
            is_enemy = isinstance(target, Enemy)
            if is_enemy and not melee and point[1] > target.position.y + target.height * 0.8:
                damage *= 2  # head shot
            target.on_damage(damage, self)
            self.player.hit_marker = 0.15
            self.sound("hit")
            self.burst(point, target.blood if is_enemy else (0.8, 0.6, 0.3), 6)
        elif dist < max_dist:
            self.burst(point, (0.6, 0.6, 0.55), 3)
            if melee:
                self.sound("button")

    def explode(self, center, radius, damage):
        self.sound("explode", center)
        self.burst(center, (1.0, 0.55, 0.1), 60)
        self.noise = max(self.noise, 40.0)
        p = self.player
        dist = math.dist(center, p.chest())
        self.shake = max(self.shake, max(0.0, 1.0 - dist / 15.0))
        if dist < radius and self.line_of_sight(center, p.chest()):
            p.take_damage(damage * 0.5 * (1 - dist / radius), self)
        for obj in self.enemies + list(self.movers):
            if obj.enabled and obj.shootable:
                d = math.dist(center, obj.center())
                if d < radius and self.line_of_sight(center, obj.center()):
                    obj.on_damage(damage * (1 - d / radius * 0.6), self)

    def drop(self, kind, pos):
        item = create_drop(kind, pos) if kind else None
        if item:
            self.objects.append(item)

    def tracer(self, a, b, color):
        self.tracers.append([a, b, color, 0.06])

    def burst(self, pos, color, count):
        for _ in range(count):
            velocity = [random.uniform(-3, 3), random.uniform(-1, 4), random.uniform(-3, 3)]
            self.particles.append([list(pos), velocity, color, random.uniform(0.25, 0.8)])
        del self.particles[:-400]

    def fireball(self, start, target, damage, yaw_offset=0.0):
        d = [t - s for s, t in zip(start, target)]
        length = math.sqrt(sum(v * v for v in d)) or 1.0
        d = [v / length for v in d]
        a = math.radians(yaw_offset)
        d = [d[0] * math.cos(a) - d[2] * math.sin(a), d[1], d[0] * math.sin(a) + d[2] * math.cos(a)]
        self.fireballs.append([list(start), [v * 11 for v in d], damage, 5.0])
        self.sound("fireball", start)

    def use_target(self):
        """The usable object in front of the player, if any."""
        dist, target = self.raycast(self.player.eye(), self.player.forward(), 2.8, include_enemies=False)
        if target is not None and target.usable and not getattr(target, "pressed", False):
            return target
        return None

    def use(self):
        target = self.use_target()
        if target:
            target.use(self)

    def finish(self, next_map):
        if self.next_map is None:
            self.next_map = next_map

    # ----- simulation -----
    def update(self, dt):
        for obj in self.objects:
            if obj.enabled:
                obj.update(dt, self)
        self._separate()
        self.noise = 0.0
        self.shake = max(0.0, self.shake - dt)
        for m in self.messages:
            m[1] -= dt
        self.messages = [m for m in self.messages if m[1] > 0]
        self.objects = [o for o in self.objects if o.enabled]
        for t in self.tracers:
            t[3] -= dt
        self.tracers = [t for t in self.tracers if t[3] > 0]
        for p in self.particles:
            p[1][1] -= 9 * dt
            p[0] = [a + v * dt for a, v in zip(p[0], p[1])]
            p[3] -= dt
        self.particles = [p for p in self.particles if p[3] > 0]
        self._update_fireballs(dt)

    def _separate(self):
        """Keeps living enemies from standing inside each other or inside the player."""
        live = [e for e in self.enemies if e.alive and e.active and e.speed > 0]
        p = self.player
        for i, a in enumerate(live):
            others = [(b.position.x, b.position.z, b.radius) for b in live[i + 1:]]
            if abs(p.y - a.position.y) < a.height:
                others.append((p.x, p.z, p.radius))
            for x, z, radius in others:
                dx, dz = a.position.x - x, a.position.z - z
                dist = math.hypot(dx, dz)
                overlap = a.radius + radius - dist
                if overlap > 0 and dist > 1e-4:
                    pos = tuple(a.position)
                    new, *_ = move_body(pos, (dx / dist * overlap, 0, dz / dist * overlap), a.radius,
                                        a.height, self.solids_near(pos, 3.0, a))
                    a.position.x, a.position.z = new[0], new[2]

    def _update_fireballs(self, dt):
        alive = []
        for ball in self.fireballs:
            pos, velocity, damage, life = ball
            speed = math.sqrt(sum(v * v for v in velocity))
            direction = [v / speed for v in velocity]
            wall, _ = self.raycast(pos, direction, speed * dt, include_enemies=False)
            ball[0] = [a + v * dt for a, v in zip(pos, velocity)]
            ball[3] = life - dt
            hit_player = overlaps(self.player.box(), ([v - 0.25 for v in ball[0]], [v + 0.25 for v in ball[0]]))
            if hit_player:
                self.player.take_damage(damage, self)
            if hit_player or wall < speed * dt or ball[3] <= 0:
                self.burst(ball[0], (0.4, 1.0, 0.5), 10)
            else:
                alive.append(ball)
        self.fireballs = alive

    # ----- drawing -----
    def build_static(self):
        self.static_list = glGenLists(1)
        # Textures must be uploaded before compiling a list, or the upload is recorded in it.
        for obj in self.objects:
            Renderer.load_texture(obj.texture_path)
        Renderer.load_texture("@white")
        glNewList(self.static_list, GL_COMPILE)
        for obj in self.objects:
            if obj.static:
                obj.draw()
        glEndList()

    def draw(self):
        if self.static_list is None:
            self.build_static()
        glCallList(self.static_list)
        for obj in self.objects:
            if not obj.static:
                obj.draw()
        for ball in self.fireballs:
            box(*ball[0], 0.4, 0.4, 0.4, (0.5, 1.0, 0.5))
        for pos, _, color, life in self.particles:
            s = 0.04 + life * 0.05
            box(*pos, s, s, s, color)
        if self.tracers:
            glDisable(GL_LIGHTING)
            Renderer.bind(0)
            glLineWidth(2.0)
            glBegin(GL_LINES)
            for a, b, color, _ in self.tracers:
                glColor3f(*color)
                glVertex3f(*a)
                glVertex3f(*b)
            glEnd()
            glEnable(GL_LIGHTING)

    def dispose(self):
        if self.static_list is not None:
            glDeleteLists(self.static_list, 1)
            self.static_list = None
