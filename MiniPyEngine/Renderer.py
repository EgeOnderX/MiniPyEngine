"""Textures (files and procedural), box drawing and the optional per-pixel shader."""
import os
import random

import pygame
from OpenGL.GL import *
from OpenGL.GL import shaders

import Settings

MAX_TEXTURE_SIZE = 1024
TEXTURE_CACHE = {}
_reset_hooks = []


def on_context_reset(hook):
    """Register a function that drops GPU handles when a new GL context is created."""
    _reset_hooks.append(hook)
    return hook


def reset_gpu_caches():
    TEXTURE_CACHE.clear()
    for hook in _reset_hooks:
        hook()


def _upload(surface):
    w, h = surface.get_size()
    data = pygame.image.tostring(surface, "RGBA", True)
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    glGenerateMipmap(GL_TEXTURE_2D)
    return tex


def _procedural(name):
    """Tiny 64x64 generated textures so that levels need no image files."""
    rng = random.Random(name)
    palette = {
        "concrete": (128, 128, 124), "tile": (170, 176, 172), "metal": (105, 115, 125),
        "rust": (130, 82, 55), "hazard": (215, 175, 30), "lab": (190, 200, 205),
        "dirt": (112, 96, 70), "grass": (78, 104, 58), "toxic": (80, 190, 40),
        "screen": (20, 60, 70), "rock": (95, 88, 80), "brick": (135, 75, 60),
        "white": (255, 255, 255),
    }
    base = palette.get(name, (150, 60, 150))
    surf = pygame.Surface((64, 64), pygame.SRCALPHA)
    noise = 0 if name == "white" else 14
    for y in range(64):
        for x in range(64):
            n = rng.randint(-noise, noise)
            surf.set_at((x, y), tuple(max(0, min(255, c + n)) for c in base))
    dark = tuple(c // 2 for c in base)
    if name in ("tile", "lab"):
        for i in (0, 32):
            pygame.draw.line(surf, dark, (i, 0), (i, 63))
            pygame.draw.line(surf, dark, (0, i), (63, i))
    elif name == "metal":
        pygame.draw.rect(surf, dark, (0, 0, 64, 64), 2)
        for p in ((6, 6), (57, 6), (6, 57), (57, 57)):
            pygame.draw.circle(surf, dark, p, 3)
    elif name == "hazard":
        for i in range(-64, 64, 32):
            pygame.draw.polygon(surf, (30, 30, 30), [(i, 63), (i + 16, 63), (i + 80, 0), (i + 64, 0)])
    elif name == "brick":
        for row, y in enumerate(range(0, 64, 16)):
            pygame.draw.line(surf, (170, 160, 150), (0, y), (63, y), 2)
            for x in range(row % 2 * 16, 64, 32):
                pygame.draw.line(surf, (170, 160, 150), (x, y), (x, y + 16), 2)
    elif name == "screen":
        for y in range(8, 60, 8):
            pygame.draw.line(surf, (80, 240, 190), (6, y), (rng.randint(20, 58), y), 2)
    return surf


def load_texture(texture_path):
    """Loads an image file, or a generated texture for names starting with '@'."""
    if not texture_path:
        return 0
    key = texture_path if texture_path.startswith("@") else Settings.path(texture_path)
    if key in TEXTURE_CACHE:
        return TEXTURE_CACHE[key]
    try:
        if key.startswith("@"):
            surface = _procedural(key[1:])
        else:
            if not os.path.exists(key):
                return 0
            surface = pygame.image.load(key)
            w, h = surface.get_size()
            if max(w, h) > MAX_TEXTURE_SIZE:  # huge images waste VRAM and load slowly
                k = MAX_TEXTURE_SIZE / max(w, h)
                if surface.get_bitsize() < 24:
                    surface = surface.convert_alpha()
                surface = pygame.transform.smoothscale(surface, (max(1, int(w * k)), max(1, int(h * k))))
        TEXTURE_CACHE[key] = _upload(surface)
    except (pygame.error, ValueError, GLError) as e:
        print(f"[ERROR] Failed to load texture '{texture_path}': {e}")
        TEXTURE_CACHE[key] = 0
    return TEXTURE_CACHE[key]


def bind(tex):
    # A white texture stands in for "no texture", so shaders need no special case.
    glBindTexture(GL_TEXTURE_2D, tex or load_texture("@white"))


_FACES = (  # normal, four corners, (u axis, v axis)
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), (0, 1)),
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)), (0, 1)),
    ((0, 1, 0), ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)), (0, 2)),
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), (0, 2)),
    ((1, 0, 0), ((1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)), (2, 1)),
    ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), (2, 1)),
)


def textured_box(lo, hi, tex, tile=2.0, color=(1, 1, 1), cell=4.0):
    """World space box with repeating texture. Faces are split so vertex lighting works."""
    bind(tex)
    glColor3f(*color)
    size = [b - a for a, b in zip(lo, hi)]
    glBegin(GL_QUADS)
    for normal, corners, (ua, va) in _FACES:
        nu = max(1, int(size[ua] / cell + 0.999))
        nv = max(1, int(size[va] / cell + 0.999))
        p = [[lo[i] + c[i] * size[i] for i in range(3)] for c in corners]
        glNormal3f(*normal)
        for i in range(nu):
            for j in range(nv):
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    u, v = (i + du) / nu, (j + dv) / nv
                    glTexCoord2f(u * size[ua] / tile, v * size[va] / tile)
                    glVertex3f(*(p[0][k] + (p[1][k] - p[0][k]) * u + (p[3][k] - p[0][k]) * v
                                 for k in range(3)))
    glEnd()


def box(cx, cy, cz, sx, sy, sz, color):
    """Flat coloured box used to build characters, items and the view model."""
    bind(0)
    glColor3f(*color)
    glBegin(GL_QUADS)
    for normal, corners, _ in _FACES:
        glNormal3f(*normal)
        for c in corners:
            glVertex3f(cx + (c[0] - .5) * sx, cy + (c[1] - .5) * sy, cz + (c[2] - .5) * sz)
    glEnd()


_VERTEX = """
#version 120
varying vec3 pos; varying vec3 normal;
void main() {
    pos = vec3(gl_ModelViewMatrix * gl_Vertex);
    normal = gl_NormalMatrix * gl_Normal;
    gl_FrontColor = gl_Color;
    gl_TexCoord[0] = gl_MultiTexCoord0;
    gl_Position = gl_ProjectionMatrix * vec4(pos, 1.0);
}
"""

_FRAGMENT = """
#version 120
uniform sampler2D tex;
uniform int lights;
uniform float glow;
varying vec3 pos; varying vec3 normal;
void main() {
    vec4 base = texture2D(tex, gl_TexCoord[0].st) * gl_Color;
    vec3 n = normalize(normal);
    vec3 light = gl_LightModel.ambient.rgb + vec3(glow);
    for (int i = 0; i < 8; i++) {
        if (i >= lights) break;
        vec4 p = gl_LightSource[i].position;
        vec3 l = p.xyz - pos * p.w;
        float d = length(l);
        float att = p.w == 0.0 ? 1.0 :
            1.0 / (1.0 + gl_LightSource[i].quadraticAttenuation * d * d);
        light += gl_LightSource[i].diffuse.rgb * max(dot(n, l / d), 0.0) * att;
    }
    float fog = clamp((gl_Fog.end - length(pos)) * gl_Fog.scale, 0.0, 1.0);
    gl_FragColor = vec4(mix(gl_Fog.color.rgb, base.rgb * light, fog), base.a);
}
"""


class Shader:
    def __init__(self):
        self.program = None
        try:
            self.program = shaders.compileProgram(
                shaders.compileShader(_VERTEX, GL_VERTEX_SHADER),
                shaders.compileShader(_FRAGMENT, GL_FRAGMENT_SHADER), validate=False)
            self.u_lights = glGetUniformLocation(self.program, "lights")
            self.u_glow = glGetUniformLocation(self.program, "glow")
        except Exception as e:  # any driver problem falls back to fixed function
            print(f"[WARNING] Shader unavailable, using fixed function: {e}")

    def use(self, lights, glow=0.0):
        if self.program:
            glUseProgram(self.program)
            glUniform1i(self.u_lights, lights)
            glUniform1f(self.u_glow, glow)

    def stop(self):
        if self.program:
            glUseProgram(0)
