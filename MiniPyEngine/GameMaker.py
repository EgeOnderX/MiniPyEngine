"""Game Maker: a small top-down editor for .mpf maps.

    python GameMaker.py [Maps/name.mpf]
"""
import glob
import os
import subprocess
import sys

import pygame

import Settings

# type: (colour, default scale, default y, default extra parameters)
PALETTE = {
    "Block": ((150, 150, 145), (4, 4, 1), 2, ""),
    "Walls": ((180, 180, 190), (6, 4, 1), 2, ""),
    "Floor": ((90, 80, 70), (20, 1, 20), 0, ""),
    "Crate": ((180, 130, 60), (0.5, 0.5, 0.5), 0, ""),
    "Door": ((110, 140, 170), (3, 3, 0.4), 1.5, "id=door1"),
    "Button": ((230, 70, 60), (1, 1, 1), 1.3, "target=door1"),
    "Trigger": ((200, 80, 220), (3, 2, 3), 1, "msg=Hello!"),
    "Exit": ((60, 255, 140), (2, 2, 2), 1, "next="),
    "Hazard": ((80, 220, 40), (4, 0.2, 4), 0.1, "dps=20"),
    "Barrel": ((200, 50, 40), (1, 1, 1), 0, ""),
    "Health": ((255, 255, 255), (1, 1, 1), 0, "amount=25"),
    "Armor": ((60, 130, 255), (1, 1, 1), 0, "amount=25"),
    "Ammo": ((230, 200, 60), (1, 1, 1), 0, "type=pistol"),
    "Weapon": ((255, 150, 0), (1, 1, 1), 0, "name=shotgun"),
    "Keycard": ((80, 180, 255), (1, 1, 1), 0, "color=blue"),
    "Crawler": ((210, 190, 110), (1, 1, 1), 0, ""),
    "Infected": ((120, 180, 90), (1, 1, 1), 0, ""),
    "Soldier": ((80, 120, 60), (1, 1, 1), 0, ""),
    "Turret": ((120, 130, 150), (1, 1, 1), 0, ""),
    "Boss": ((160, 60, 190), (1, 1, 1), 0, ""),
}
# Extra presets reachable with V while such an object is selected.
VARIANTS = {
    "Ammo": ["type=pistol", "type=shell", "type=rifle", "type=sniper"],
    "Weapon": ["name=wrench", "name=pistol", "name=shotgun", "name=rifle", "name=sniper"],
    "Keycard": ["color=blue", "color=red", "color=yellow"],
}
SIDEBAR = 170


def number(v):
    return f"{v:g}"


class Item:
    def __init__(self, kind, pos, rot, scale, extra):
        self.kind, self.pos, self.rot, self.scale, self.extra = kind, pos, rot, scale, extra

    def line(self):
        values = ", ".join(",".join(number(v) for v in part) for part in (self.pos, self.rot, self.scale))
        return f"object: {self.kind}, {values}" + "".join(f", {e}" for e in self.extra)

    def copy(self):
        return Item(self.kind, list(self.pos), list(self.rot), list(self.scale), list(self.extra))

    def footprint(self):
        """Width and depth on the ground, accounting for quarter turns."""
        sx, sz = self.scale[0], self.scale[2]
        if self.kind == "Crate":
            sx, sz = sx * 2, sz * 2
        if PALETTE.get(self.kind, (0, 0, 0, ""))[1] == (1, 1, 1) and self.kind != "Crate":
            sx = sz = 0.8
        return (sz, sx) if round(self.rot[1] / 90) % 2 else (sx, sz)


class Document:
    def __init__(self, path):
        self.path = path
        self.header, self.items = [], []
        self.dirty = False
        self.history = []
        if os.path.exists(Settings.path(path)):
            with open(Settings.path(path), encoding="utf-8-sig") as f:
                for line in f.read().splitlines():
                    item = self._parse(line)
                    if item:
                        self.items.append(item)
                    else:
                        self.header.append(line)
        else:
            self.header = ["# New map", "spawn: 0,0,5,0"]
            self.items = [Item("Floor", [0, 0, 0], [0, 0, 0], [30, 1, 30], [])]
            self.dirty = True

    @staticmethod
    def _parse(line):
        if not line.strip().startswith("object:"):
            return None
        parts = [p.strip() for p in line.split(":", 1)[1].split(",")]
        try:
            v = [float(p) for p in parts[1:10]]
            if len(v) < 9:
                return None
        except ValueError:
            return None
        return Item(parts[0], v[0:3], v[3:6], v[6:9], parts[10:])

    def spawn(self, value=None):
        for i, line in enumerate(self.header):
            if line.startswith("spawn:"):
                if value:
                    self.header[i] = "spawn: " + ",".join(number(v) for v in value)
                try:
                    return [float(v) for v in self.header[i].split(":")[1].split(",")]
                except ValueError:
                    break
        value = value or [0, 0, 5, 0]
        self.header.append("spawn: " + ",".join(number(v) for v in value))
        return value

    def remember(self):
        self.history = (self.history + [(list(self.header), [i.copy() for i in self.items])])[-60:]
        self.dirty = True

    def undo(self):
        if self.history:
            self.header, self.items = self.history.pop()
            self.dirty = True

    def save(self):
        with open(Settings.path(self.path), "w", encoding="utf-8") as f:
            f.write("\n".join(self.header + [i.line() for i in self.items]) + "\n")
        self.dirty = False


class Editor:
    HELP = ("LMB place/select/drag  RMB pan  Wheel zoom  Del delete  Ctrl+D copy  Ctrl+Z undo",
            "Arrows width/depth  PgUp/PgDn height  Home/End size Y  R rotate  V variant  Enter edit params",
            "P set spawn  G snap  H hide floors  Ctrl+S save  Ctrl+N new  Tab next map (saves)  F5 play  Esc deselect")

    def __init__(self, path):
        pygame.init()
        self.screen = pygame.display.set_mode((1200, 760), pygame.RESIZABLE)
        self.font = pygame.font.SysFont(["Arial", "DejaVu Sans"], 15)
        self.doc = Document(path)
        self.zoom, self.center = 10.0, [0.0, -10.0]
        self.tool = self.selected = self.typing = None
        self.drag = False
        self.snap, self.floors = 0.5, True
        self.status = ""
        self.quit_armed = False

    # world (x, z) <-> screen
    def to_screen(self, x, z):
        w, h = self.screen.get_size()
        return (SIDEBAR + (w - SIDEBAR) / 2 + (x - self.center[0]) * self.zoom,
                h / 2 + (z - self.center[1]) * self.zoom)

    def to_world(self, sx, sy):
        w, h = self.screen.get_size()
        return ((sx - SIDEBAR - (w - SIDEBAR) / 2) / self.zoom + self.center[0],
                (sy - h / 2) / self.zoom + self.center[1])

    def snapped(self, v):
        return round(v / self.snap) * self.snap

    def rect(self, item):
        w, d = item.footprint()
        x, y = self.to_screen(item.pos[0] - w / 2, item.pos[2] - d / 2)
        return pygame.Rect(x, y, max(4, w * self.zoom), max(4, d * self.zoom))

    def pick(self, pos):
        hits = [i for i in self.doc.items
                if (self.floors or i.kind != "Floor") and self.rect(i).collidepoint(pos)]
        return min(hits, key=lambda i: i.footprint()[0] * i.footprint()[1], default=None)

    def click(self, pos):
        if pos[0] < SIDEBAR:
            index = (pos[1] - 8) // 26
            if 0 <= index < len(PALETTE):
                self.tool = list(PALETTE)[index]
                self.selected = None
            return
        x, z = (self.snapped(v) for v in self.to_world(*pos))
        if self.tool:
            _, scale, y, extra = PALETTE[self.tool]
            self.doc.remember()
            self.selected = Item(self.tool, [x, y, z], [0, 0, 0], list(scale), [extra] if extra else [])
            self.doc.items.append(self.selected)
            if not pygame.key.get_mods() & pygame.KMOD_SHIFT:  # Shift places several
                self.tool = None
            return
        self.selected = self.pick(pos)
        if self.selected:
            self.doc.remember()
            self.drag = (self.selected.pos[0] - x, self.selected.pos[2] - z)

    def files(self):
        found = sorted(glob.glob(Settings.path("Maps", "*.mpf")))
        return [os.path.relpath(f, Settings.BASE_DIR).replace(os.sep, "/") for f in found]

    def open(self, path):
        if self.doc.dirty:
            self.doc.save()
        self.doc, self.selected = Document(path), None

    def key(self, event):
        ctrl = event.mod & pygame.KMOD_CTRL
        item = self.selected
        if self.typing is not None:
            if event.key == pygame.K_RETURN:
                self.doc.remember()
                item.extra = [p.strip() for p in self.typing.split(",") if p.strip()]
                self.typing = None
            elif event.key == pygame.K_ESCAPE:
                self.typing = None
            elif event.key == pygame.K_BACKSPACE:
                self.typing = self.typing[:-1]
            elif event.unicode.isprintable():
                self.typing += event.unicode
            return
        if ctrl and event.key == pygame.K_s:
            self.doc.save()
            self.status = "Saved"
        elif ctrl and event.key == pygame.K_z:
            self.doc.undo()
            self.selected = None
        elif ctrl and event.key == pygame.K_n:
            n = 1
            while os.path.exists(Settings.path("Maps", f"custom{n}.mpf")):
                n += 1
            self.open(f"Maps/custom{n}.mpf")
        elif event.key == pygame.K_TAB:
            files = self.files()
            if files:
                i = files.index(self.doc.path) + 1 if self.doc.path in files else 0
                self.open(files[i % len(files)])
        elif event.key == pygame.K_F5:
            self.doc.save()
            subprocess.Popen([sys.executable, Settings.path("Engine.py"), self.doc.path], cwd=Settings.BASE_DIR)
        elif event.key == pygame.K_ESCAPE:
            self.tool = self.selected = None
        elif event.key == pygame.K_g:
            self.snap = {0.5: 1.0, 1.0: 0.25, 0.25: 0.5}[self.snap]
        elif event.key == pygame.K_h:
            self.floors = not self.floors
        elif event.key == pygame.K_p:
            x, z = (self.snapped(v) for v in self.to_world(*pygame.mouse.get_pos()))
            self.doc.remember()
            self.doc.spawn([x, 0, z, self.doc.spawn()[3]])
        elif item:
            self.edit(item, event.key, ctrl)

    def edit(self, item, key, ctrl):
        step = self.snap
        sizes = {pygame.K_LEFT: (0, -step), pygame.K_RIGHT: (0, step), pygame.K_UP: (2, step),
                 pygame.K_DOWN: (2, -step), pygame.K_HOME: (1, step), pygame.K_END: (1, -step)}
        if key == pygame.K_DELETE:
            self.doc.remember()
            self.doc.items.remove(item)
            self.selected = None
        elif ctrl and key == pygame.K_d:
            self.doc.remember()
            self.selected = item.copy()
            self.selected.pos[0] += 1
            self.selected.pos[2] += 1
            self.doc.items.append(self.selected)
        elif key == pygame.K_RETURN:
            self.typing = ", ".join(item.extra)
        elif key in sizes:
            axis, change = sizes[key]
            self.doc.remember()
            item.scale[axis] = max(0.25, item.scale[axis] + change)
        elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.doc.remember()
            item.pos[1] += step if key == pygame.K_PAGEUP else -step
        elif key == pygame.K_r:
            self.doc.remember()
            item.rot[1] = (item.rot[1] + 45) % 360
        elif key == pygame.K_v and item.kind in VARIANTS:
            options = VARIANTS[item.kind]
            current = item.extra[0] if item.extra else ""
            self.doc.remember()
            i = options.index(current) + 1 if current in options else 0
            item.extra = [options[i % len(options)]] + item.extra[1:]

    def label(self, text, pos, color=(230, 230, 230)):
        self.screen.blit(self.font.render(text, True, color), pos)

    def draw(self):
        screen = self.screen
        w, h = screen.get_size()
        screen.fill((24, 24, 30))
        x0, z0 = self.to_world(SIDEBAR, 0)
        x1, z1 = self.to_world(w, h)
        step = 5 if self.zoom < 14 else 1
        for gx in range(int(x0 // step) * step, int(x1) + step, step):
            sx = self.to_screen(gx, 0)[0]
            pygame.draw.line(screen, (80, 80, 100) if gx == 0 else (40, 40, 50), (sx, 0), (sx, h))
        for gz in range(int(z0 // step) * step, int(z1) + step, step):
            sy = self.to_screen(0, gz)[1]
            pygame.draw.line(screen, (80, 80, 100) if gz == 0 else (40, 40, 50), (SIDEBAR, sy), (w, sy))
        for item in sorted(self.doc.items, key=lambda i: (i.kind != "Floor", i.pos[1])):
            if item.kind == "Floor" and not self.floors:
                continue
            color = PALETTE.get(item.kind, ((200, 0, 200),))[0]
            if item.kind in ("Floor", "Trigger", "Exit"):
                pygame.draw.rect(screen, color, self.rect(item), 1)
            else:
                pygame.draw.rect(screen, color, self.rect(item))
            if item is self.selected:
                pygame.draw.rect(screen, (255, 255, 0), self.rect(item).inflate(4, 4), 2)
        sx, sz = self.to_screen(self.doc.spawn()[0], self.doc.spawn()[2])
        pygame.draw.circle(screen, (0, 255, 255), (sx, sz), 7)
        self.label("spawn", (sx + 9, sz - 8), (0, 255, 255))

        pygame.draw.rect(screen, (40, 40, 52), (0, 0, SIDEBAR, h))
        for i, (name, spec) in enumerate(PALETTE.items()):
            y = 8 + i * 26
            if name == self.tool:
                pygame.draw.rect(screen, (90, 80, 20), (2, y - 2, SIDEBAR - 4, 24))
            pygame.draw.rect(screen, spec[0], (10, y + 3, 14, 14))
            self.label(name, (32, y + 1))
        info = f"{self.doc.path}{' *' if self.doc.dirty else ''}   snap {self.snap}   {self.status}"
        item = self.selected
        if item:
            info += (f"   |  {item.kind} pos {','.join(map(number, item.pos))} size "
                     f"{','.join(map(number, item.scale))} [{', '.join(item.extra)}]")
        self.label(info, (SIDEBAR + 10, 8), (255, 220, 0))
        if self.typing is not None:
            pygame.draw.rect(screen, (0, 0, 0), (SIDEBAR + 8, 30, w - SIDEBAR - 16, 26))
            self.label(f"params (key=value, ...): {self.typing}_", (SIDEBAR + 14, 34))
        for i, line in enumerate(self.HELP):
            self.label(line, (SIDEBAR + 10, h - 62 + i * 19), (170, 170, 190))
        pygame.display.flip()

    def run(self):
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    if not self.doc.dirty or self.quit_armed:
                        return
                    self.quit_armed = True
                    self.status = "Unsaved! Ctrl+S to save, or close again to discard."
                elif event.type == pygame.KEYDOWN:
                    self.status = ""
                    self.key(event)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.drag = False
                elif event.type == pygame.MOUSEMOTION:
                    if event.buttons[2]:
                        self.center[0] -= event.rel[0] / self.zoom
                        self.center[1] -= event.rel[1] / self.zoom
                    elif self.drag and self.selected:
                        x, z = self.to_world(*event.pos)
                        self.selected.pos[0] = self.snapped(x + self.drag[0])
                        self.selected.pos[2] = self.snapped(z + self.drag[1])
                elif event.type == pygame.MOUSEWHEEL:
                    self.zoom = max(3.0, min(60.0, self.zoom * 1.15 ** event.y))
            self.draw()
            clock.tick(60)


if __name__ == "__main__":
    Editor(sys.argv[1] if len(sys.argv) > 1 else "Maps/default.mpf").run()
    pygame.quit()
