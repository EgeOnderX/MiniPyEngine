"""OBJ/MTL loading and the .mpf map parser."""
import os

from OpenGL.GL import *

import Renderer
import Settings
from Maths.Light import Light
from Renderer import TEXTURE_CACHE, load_texture  # re-exported for custom objects

_MODEL_CACHE = {}
Renderer.on_context_reset(_MODEL_CACHE.clear)


class OBJModel:
    def __init__(self, filename, fallback_texture=None):
        self.vertices, self.texcoords, self.normals, self.faces = [], [], [], []
        self.materials = {}
        self.gl_list = None
        self.bounds = ((-0.5, -0.5, -0.5), (0.5, 0.5, 0.5))
        self.fallback_texture_id = load_texture(fallback_texture)
        if os.path.exists(filename):
            self.load_obj(filename)
            if self.vertices:
                axes = list(zip(*self.vertices))
                self.bounds = tuple(map(min, axes)), tuple(map(max, axes))
                self.compile_display_list()
        else:
            print(f"[WARNING] OBJModel: File '{filename}' not found!")

    @staticmethod
    def cached(filename, fallback_texture=None):
        """One parsed model and display list per file, however many objects use it."""
        key = (filename, fallback_texture)
        if key not in _MODEL_CACHE:
            _MODEL_CACHE[key] = OBJModel(filename, fallback_texture)
        return _MODEL_CACHE[key]

    def load_obj(self, filename):
        folder = os.path.dirname(filename)
        material = None

        def index(text, count):
            if not text:
                return None
            i = int(text)
            return i - 1 if i > 0 else count + i  # negative indices are relative

        with open(filename, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                parts = line.split()
                if not parts or parts[0].startswith("#"):
                    continue
                tag = parts[0]
                if tag == "v":
                    self.vertices.append([float(v) for v in parts[1:4]])
                elif tag == "vt":
                    self.texcoords.append([float(v) for v in parts[1:3]])
                elif tag == "vn":
                    self.normals.append([float(v) for v in parts[1:4]])
                elif tag == "f":
                    face = []
                    for vertex in parts[1:]:
                        w = vertex.split("/") + ["", ""]
                        face.append((index(w[0], len(self.vertices)), index(w[1], len(self.texcoords)),
                                     index(w[2], len(self.normals))))
                    self.faces.append((face, material))
                elif tag == "usemtl":
                    material = parts[1]
                elif tag == "mtllib":
                    self.load_mtl(os.path.join(folder, parts[1]))

    def load_mtl(self, filename):
        if not os.path.exists(filename):
            return
        folder = os.path.dirname(filename)
        name = None
        with open(filename, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                parts = line.split()
                if not parts:
                    continue
                if parts[0] == "newmtl":
                    name = parts[1]
                    self.materials[name] = {"texture": 0, "kd": (1.0, 1.0, 1.0)}
                elif name and parts[0] == "map_Kd":
                    tex = parts[-1].replace("\\", "/")
                    full = os.path.join(folder, tex)
                    if not os.path.exists(full):  # exporters often write stale folders
                        full = os.path.join(folder, os.path.basename(tex))
                    self.materials[name]["texture"] = load_texture(full)
                elif name and parts[0] == "Kd":
                    self.materials[name]["kd"] = tuple(float(v) for v in parts[1:4])

    def compile_display_list(self):
        self.gl_list = glGenLists(1)
        glNewList(self.gl_list, GL_COMPILE)
        groups = {}
        for face, material in self.faces:
            groups.setdefault(material, []).append(face)
        for material, faces in groups.items():
            mat = self.materials.get(material)
            textured = mat["texture"] if mat else 0
            tex = textured or self.fallback_texture_id
            Renderer.bind(tex)
            glColor3f(1, 1, 1) if tex else glColor3f(*(mat["kd"] if mat else (1, 1, 1)))
            glBegin(GL_TRIANGLES)
            for face in faces:
                for i in range(1, len(face) - 1):
                    for v, t, n in (face[0], face[i], face[i + 1]):
                        if n is not None and n < len(self.normals):
                            glNormal3fv(self.normals[n])
                        if t is not None and t < len(self.texcoords):
                            glTexCoord2fv(self.texcoords[t])
                        glVertex3fv(self.vertices[v])
            glEnd()
        glEndList()

    def draw(self):
        if self.gl_list:
            glCallList(self.gl_list)


def parse_floats(text, count, fallback):
    try:
        values = tuple(float(v) for v in text.split(","))
    except ValueError:
        return fallback
    return values if len(values) == count else fallback


class MapData:
    def __init__(self):
        self.objects = []
        self.lights = []
        self.spawn = (0.0, 0.0, 5.0, 0.0)  # x, y (feet), z, yaw
        self.sky = (0.45, 0.6, 0.75)
        self.fog = (40.0, 140.0)
        self.ambient = None
        self.sun = 0.7
        self.title = ""
        self.objective = ""
        self.errors = []
        self.unarmed = False  # "unarmed: 1" starts the player with empty hands


def object_registry():
    from Objects.Ammo.Ammo import Ammo
    from Objects.Crate.Crate import Crate
    from Objects.Cube.cube import Cube
    from Objects.Floor.Floor import Floor
    from Objects.Game.Enemies import Boss, Crawler, Infected, Soldier, Turret
    from Objects.Game.Interactive import Button, Door, Exit, Hazard, Trigger
    from Objects.Game.Pickups import Armor, Health, Keycard, Weapon
    from Objects.Game.Props import Barrel, Block
    from Objects.Gun.Gun import Gun
    from Objects.TexturedCube.TexturedCube import TexturedCube
    from Objects.Walls.Walls import Walls

    classes = (Ammo, Armor, Barrel, Block, Boss, Button, Crate, Crawler, Cube, Door, Exit,
               Floor, Gun, Hazard, Health, Infected, Keycard, Soldier, TexturedCube, Trigger,
               Turret, Walls, Weapon)
    return {c.__name__: c for c in classes}


class MapLoader:
    def __init__(self):
        self.registry = object_registry()

    def load(self, map_path):
        data = MapData()
        full = Settings.path(map_path)
        if not os.path.exists(full):
            data.errors.append(f"Map file '{map_path}' not found")
        else:
            with open(full, "r", encoding="utf-8-sig") as f:
                for number, line in enumerate(f, 1):
                    try:
                        self._parse(line.strip(), data)
                    except (ValueError, TypeError, IndexError) as e:
                        data.errors.append(f"line {number}: {e}")
        for error in data.errors:
            print(f"[ERROR] MapLoader: {error}")
        return data

    def load_map(self, map_path):
        return self.load(map_path).objects

    def _parse(self, line, data):
        if not line or line.startswith("#") or ":" not in line:
            return
        key, value = (s.strip() for s in line.split(":", 1))
        if key == "object":
            parts = [p.strip() for p in value.split(",")]
            if len(parts) < 10:
                raise ValueError("object needs: Type, position, rotation, scale")
            cls = self.registry.get(parts[0])
            if cls is None:
                raise ValueError(f"unknown object type '{parts[0]}'")
            numbers = [float(p) for p in parts[1:10]]
            texture, params = None, {}
            for extra in parts[10:]:
                if "=" in extra:
                    k, v = extra.split("=", 1)
                    params[k.strip()] = v.strip()
                elif extra:
                    texture = extra
            data.objects.append(cls(position=numbers[0:3], rotation=numbers[3:6],
                                    scale=numbers[6:9], texture_path=texture, **params))
        elif key == "spawn":
            data.spawn = parse_floats(value, 4, data.spawn)
        elif key == "sky":
            data.sky = parse_floats(value, 3, data.sky)
        elif key == "fog":
            data.fog = parse_floats(value, 2, data.fog)
        elif key == "ambient":
            data.ambient = float(value)
        elif key == "unarmed":
            data.unarmed = value == "1"
        elif key == "sun":
            data.sun = float(value)
        elif key == "light":
            v = [float(p) for p in value.split(",")]
            data.lights.append(Light(v[0:3], v[3:6], v[6]))
        elif key in ("title", "objective"):
            setattr(data, key, value)
