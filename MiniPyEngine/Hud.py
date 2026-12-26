"""All 2D drawing done on top of the 3D view (origin is the bottom-left corner)."""
import math
from collections import OrderedDict

import pygame
from OpenGL.GL import *

from Objects.Default.Weapons import ORDER, WEAPONS

YELLOW = (255, 220, 0)
WHITE = (240, 240, 240)
_FONTS = ["Arial", "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]


class Hud:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.k = max(0.6, height / 900)  # scale the interface with the window
        self.font = self._font(22)
        self.big = self._font(40)
        self.title = self._font(56)
        self.cache = OrderedDict()

    def _font(self, size):
        return pygame.font.SysFont(_FONTS, int(size * self.k), bold=True)

    def begin(self):
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.w, 0, self.h, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        for cap in (GL_DEPTH_TEST, GL_LIGHTING, GL_FOG, GL_CULL_FACE):
            glDisable(cap)
        glPolygonMode(GL_FRONT_AND_BACK, GL_FILL)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    def end(self):
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

    def quad(self, x, y, w, h, color, alpha=1.0, outline=False):
        glDisable(GL_TEXTURE_2D)
        glColor4f(color[0] / 255, color[1] / 255, color[2] / 255, alpha)
        glBegin(GL_LINE_LOOP if outline else GL_QUADS)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()
        glEnable(GL_TEXTURE_2D)

    def text(self, text, x, y, color=WHITE, font=None, align="left"):
        font = font or self.font
        key = (text, color, id(font))
        entry = self.cache.get(key)
        if entry is None:
            surface = font.render(text, True, color)
            w, h = surface.get_size()
            tex = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tex)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE,
                         pygame.image.tostring(surface, "RGBA", True))
            entry = self.cache[key] = (tex, w, h)
            if len(self.cache) > 256:  # drop the least recently used label only
                glDeleteTextures([self.cache.popitem(last=False)[1][0]])
        else:
            self.cache.move_to_end(key)
        tex, w, h = entry
        x -= w // 2 if align == "center" else (w if align == "right" else 0)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, tex)
        for dx, shade in ((2, (0, 0, 0, 0.8)), (0, (1, 1, 1, 1))):  # drop shadow
            glColor4f(*shade)
            glBegin(GL_QUADS)
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                glTexCoord2f(u, v)
                glVertex2f(x + dx + u * w, y - dx + v * h)
            glEnd()

    # ----- game screens -----
    def draw_game(self, world, tr, prompt):
        p, k, w, h = world.player, self.k, self.w, self.h
        if p.damage_flash > 0:
            self.quad(0, 0, w, h, (255, 0, 0), p.damage_flash * 0.6)
        if world.alarm:
            self.quad(0, 0, w, h, (255, 40, 0), 0.04 + 0.04 * math.sin(pygame.time.get_ticks() / 200))

        cx, cy = w // 2, h // 2
        if p.zoomed:
            r = h * 0.42
            self.quad(0, 0, cx - r, h, (0, 0, 0))
            self.quad(cx + r, 0, w - cx - r, h, (0, 0, 0))
            self.quad(cx - r, cy, r * 2, 1, (0, 0, 0))
            self.quad(cx, cy - r, 1, r * 2, (0, 0, 0))
        else:
            color = (255, 60, 60) if p.hit_marker > 0 else YELLOW
            gap, size = 4 + p.kick * 8, 8
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                self.quad(cx + dx * gap - 1 + min(0, dx) * size, cy + dy * gap - 1 + min(0, dy) * size,
                          size if dx else 2, size if dy else 2, color, 0.95)

        hp_color = (0, 255, 0) if p.hp >= p.max_health * .6 else (YELLOW if p.hp >= p.max_health * .3 else (255, 40, 40))
        self.text(f"HP: {p.hp}", 30 * k, 26 * k, hp_color, self.big)
        self.text(f"{tr('armor')}: {p.armor}", 30 * k, 82 * k, (120, 190, 255))
        spec = WEAPONS.get(p.current)
        if spec and spec.ammo:
            self.text(f"{p.clips.get(p.current, 0)} / {p.reserve[spec.ammo]}", w - 30 * k, 26 * k, YELLOW, self.big, "right")
        if p.current:
            self.text(tr("weapon_" + p.current), w - 30 * k, 82 * k, align="right")

        size, step = 54 * k, 64 * k
        top = cy + step * 2
        for i, name in enumerate(ORDER):
            y = top - i * step
            owned, selected = name in p.weapons, name == p.current
            self.quad(20 * k, y, size, size, YELLOW, 0.45 if selected else (0.18 if owned else 0.05))
            self.quad(20 * k, y, size, size, WHITE if selected else YELLOW, 1.0 if owned else 0.3, outline=True)
            self.text(str(i + 1), 20 * k + size / 2, y + size * 0.25, WHITE if owned else (110, 110, 110), align="center")
        for i in range(4):  # armor pips
            y = top - (i + 1) * step
            self.quad(w - 20 * k - size * 0.4, y, size * 0.4, size, (80, 160, 255), 0.6 if p.armor > i * 25 else 0.1)
        for i, card in enumerate(sorted(p.keys)):
            color = {"blue": (60, 120, 255), "red": (255, 60, 60), "yellow": YELLOW}.get(card, WHITE)
            self.quad(30 * k + i * 44 * k, 122 * k, 36 * k, 24 * k, color, 0.95)

        if p.reloading:
            self.text(tr("reloading"), cx, cy - 70 * k, align="center")
        elif prompt:
            self.text(f"[{prompt}] {tr('use')}", cx, cy - 70 * k, YELLOW, align="center")
        if world.objective:
            self.text(f"{tr('objective')}: {tr(world.objective)}", cx, h - 38 * k, YELLOW, align="center")
        for i, (message, _) in enumerate(world.messages):
            self.text(message, cx, h - (80 + i * 30) * k, align="center")

        for enemy in world.enemies:
            if enemy.__class__.__name__ == "Boss" and enemy.active and enemy.alive and enemy.alert:
                bw = w * 0.4
                self.quad(cx - bw / 2, 70 * k, bw, 14 * k, (40, 0, 0), 0.8)
                self.quad(cx - bw / 2, 70 * k, bw * max(0, enemy.hp / enemy.max_hp), 14 * k, (220, 40, 60))
                self.text(tr("boss"), cx, 90 * k, align="center")

    def buttons(self, labels):
        """Rectangles for a centred button column, in pygame (top-left) coordinates."""
        bw, bh = 340 * self.k, 50 * self.k
        return [pygame.Rect(self.w / 2 - bw / 2, self.h / 2 + i * (bh + 14) - 20, bw, bh)
                for i in range(len(labels))]

    def draw_menu(self, title, labels, mouse):
        self.quad(0, 0, self.w, self.h, (0, 0, 0), 0.7)
        self.text(title, self.w / 2, self.h / 2 + 90 * self.k, YELLOW, self.title, "center")
        for label, rect in zip(labels, self.buttons(labels)):
            hover = rect.collidepoint(mouse)
            y = self.h - rect.bottom
            self.quad(rect.x, y, rect.w, rect.h, YELLOW, 0.4 if hover else 0.15)
            self.quad(rect.x, y, rect.w, rect.h, YELLOW, 1.0 if hover else 0.6, outline=True)
            self.text(label, self.w / 2, y + rect.h * 0.22, WHITE, align="center")

    def draw_console(self, progress, history, entry):
        height = int(self.h * 0.5 * progress)
        bottom = self.h - height
        self.quad(0, bottom, self.w, height, (26, 23, 5), 0.88)
        self.quad(0, bottom, self.w, 3, YELLOW)
        y = bottom + 45 * self.k
        for line in reversed(history):
            if y > self.h - 25:
                break
            self.text(line, 20, y, (255, 235, 120))
            y += 26 * self.k
        self.text(f"> {entry}_", 20, bottom + 10, YELLOW)
