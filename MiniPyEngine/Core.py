"""Math types and the base class every map object derives from."""
import math

from OpenGL.GL import glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef


def get_xyz(obj_or_pos):
    if hasattr(obj_or_pos, "x"):
        return float(obj_or_pos.x), float(obj_or_pos.y), float(obj_or_pos.z)
    if isinstance(obj_or_pos, (tuple, list)) and len(obj_or_pos) >= 3:
        return float(obj_or_pos[0]), float(obj_or_pos[1]), float(obj_or_pos[2])
    return 0.0, 0.0, 0.0


class Vector3:
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, (tuple, list, Vector3)):
            x, y, z = get_xyz(x)
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __getitem__(self, i): return (self.x, self.y, self.z)[i]
    def __iter__(self): return iter((self.x, self.y, self.z))
    def __len__(self): return 3

    def __add__(self, o):
        ox, oy, oz = (o, o, o) if isinstance(o, (int, float)) else get_xyz(o)
        return Vector3(self.x + ox, self.y + oy, self.z + oz)

    def __sub__(self, o):
        ox, oy, oz = (o, o, o) if isinstance(o, (int, float)) else get_xyz(o)
        return Vector3(self.x - ox, self.y - oy, self.z - oz)

    def __mul__(self, s): return Vector3(self.x * s, self.y * s, self.z * s)
    def __truediv__(self, s): return Vector3() if s == 0 else self * (1.0 / s)
    def length(self): return math.sqrt(self.x ** 2 + self.y ** 2 + self.z ** 2)
    def normalize(self): return self / self.length()
    def dot(self, o): return self.x * o[0] + self.y * o[1] + self.z * o[2]

    def cross(self, o):
        return Vector3(self.y * o[2] - self.z * o[1], self.z * o[0] - self.x * o[2],
                       self.x * o[1] - self.y * o[0])

    def to_tuple(self): return (self.x, self.y, self.z)
    def __repr__(self): return f"Vector3({self.x}, {self.y}, {self.z})"


class Transform:
    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1)):
        self.position = Vector3(position)
        self.rotation = Vector3(rotation)
        self.scale = Vector3(scale)

    def apply_transformations(self):
        glTranslatef(*self.position)
        glRotatef(self.rotation.x, 1, 0, 0)
        glRotatef(self.rotation.y, 0, 1, 0)
        glRotatef(self.rotation.z, 0, 0, 1)
        glScalef(*self.scale)


class GameObject:
    solid = True        # blocks movement
    static = False      # drawn once into the level display list
    shootable = False   # reacts to bullets
    usable = False      # reacts to the use key

    def __init__(self, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1),
                 texture_path=None, **params):
        self.transform = Transform(position, rotation, scale)
        self.position = self.transform.position
        self.rotation = self.transform.rotation
        self.scale = self.transform.scale
        self.texture_path = texture_path
        self.params = params
        self.id = params.get("id")
        self.enabled = True

    def param(self, key, fallback):
        try:
            return type(fallback)(self.params.get(key, fallback))
        except ValueError:
            return fallback

    def local_bounds(self):
        """Unscaled (min, max) of the geometry around the origin."""
        return (-0.5, -0.5, -0.5), (0.5, 0.5, 0.5)

    def bounds(self):
        """World space axis aligned box; yaw (rotation.y) is taken into account."""
        lo, hi = self.local_bounds()
        p, s = self.position, self.scale
        c = math.cos(math.radians(self.rotation.y))
        n = math.sin(math.radians(self.rotation.y))
        xs, zs = [], []
        for x in (lo[0] * s.x, hi[0] * s.x):
            for z in (lo[2] * s.z, hi[2] * s.z):
                xs.append(x * c + z * n)
                zs.append(-x * n + z * c)
        return ((p.x + min(xs), p.y + lo[1] * s.y, p.z + min(zs)),
                (p.x + max(xs), p.y + hi[1] * s.y, p.z + max(zs)))

    def center(self):
        lo, hi = self.bounds()
        return tuple((a + b) / 2 for a, b in zip(lo, hi))

    def update(self, dt, world): pass

    def draw(self):
        glPushMatrix()
        self.transform.apply_transformations()
        self.draw_local()
        glPopMatrix()

    def draw_local(self): pass
    def on_damage(self, amount, world): pass
    def use(self, world): pass
    def activate(self, world): pass
