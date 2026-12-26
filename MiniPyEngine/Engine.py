"""MiniPyEngine: window, game loop, developer console and level flow.

Run a single map directly:  python Engine.py Maps/default.mpf
"""
import json
import os
import sys

import pygame
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective

import Renderer
import Settings
from Audio import Audio
from Core import GameObject, Transform, Vector3, get_xyz  # public API
from Hud import Hud
from Lang import translator
from MapLoader import MapLoader
from Maths.Light import Light
from Objects.Default.Player import Player
from Objects.Default.Weapons import MAX_AMMO, ORDER, draw_view_model
from World import World

SAVE_FILE = Settings.path("save.json")
CHEATS = ("god", "noclip", "nojump", "nocrouch", "notarget")
COMMANDS = CHEATS + ("give", "kill", "map", "restart", "pos", "fps", "clear", "help")


def load_save():
    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if os.path.exists(Settings.path(data["map"])) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


class MiniPyEngine:
    def __init__(self):
        self.settings = Settings.Settings()
        pygame.init()
        s = self.settings
        self.display_size = (s.get("ENGINE", "width", 1280), s.get("ENGINE", "height", 720))
        self.fullscreen = s.get("ENGINE", "fullscreen", False)
        self.vsync = s.get("ENGINE", "vsync", False)
        self.target_fps = s.get("ENGINE", "fps", 144)
        self.fov = s.get("ENGINE", "fov", 75.0)
        self.near_clip = s.get("ENGINE", "near_clip", 0.1)
        self.far_clip = s.get("ENGINE", "far_clip", 1000.0)
        self.render_mode = s.get("RENDER", "mode", "opengl_shader")
        self.ambient = s.get("RENDER", "ambient_strength", 0.35)
        self.wireframe = s.get("RENDER", "wireframe", False)
        self.show_fps = s.get("RENDER", "show_fps", True)
        self.default_map = s.get("MAP", "default", "Maps/kuvars_1.mpf")
        self.tr = translator(s.get("ENGINE", "lang", "en"))
        for cheat in CHEATS:
            setattr(self, cheat, s.get("CONSOLE", cheat, False))

        self.flashlight = False
        self.show_console = False
        self.console_anim_progress = 0.0
        self.console_input = ""
        self.console_history = []
        self.command_history = []
        self.command_index = 0

    # ----- setup -----
    def _open_window(self):
        pygame.display.quit()  # a fresh GL context avoids stale state between sessions
        pygame.display.init()
        flags = pygame.DOUBLEBUF | pygame.OPENGL
        size = self.display_size
        if self.fullscreen:
            flags |= pygame.FULLSCREEN
            size = (0, 0)
        try:
            screen = pygame.display.set_mode(size, flags, vsync=int(self.vsync))
        except pygame.error:
            screen = pygame.display.set_mode(size, flags)
        pygame.display.set_caption(self.settings.get("ENGINE", "title", "MiniPyEngine"))
        self.display_size = screen.get_size()
        Renderer.reset_gpu_caches()
        glViewport(0, 0, *self.display_size)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_TEXTURE_2D)
        glEnable(GL_NORMALIZE)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glShadeModel(GL_SMOOTH)
        self.hud = Hud(*self.display_size)
        self.shader = Renderer.Shader() if self.render_mode == "opengl_shader" else None
        self.audio = Audio()
        self.world = None

    def _grab(self, grabbed):
        pygame.event.set_grab(grabbed)
        pygame.mouse.set_visible(not grabbed)
        pygame.mouse.get_rel()  # forget movement made while the cursor was free

    def load_level(self, map_path, state=None, save=True):
        data = MapLoader().load(map_path)
        if data.errors and not data.objects:
            self.log(data.errors[0])
            return False
        if self.world:
            self.world.dispose()
        x, y, z, yaw = data.spawn
        player = Player(self.settings, self.bindings, (x, y, z), yaw)
        if data.unarmed:
            player.weapons, player.current = [], None
        player.restore(state)
        self.world = World(data, player, self.audio, self.tr)
        self.map_path, self.entry_state = map_path, state
        self.won = False
        self.world.notify(self.tr(data.title) if data.title else "", 4.0)
        if save and data.title:  # checkpoint at the start of every story level
            self._save(map_path, player.snapshot())
        return True

    def _save(self, map_path, state):
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump({"map": map_path, "player": state, "kills": self.kills, "time": self.play_time}, f)
        except OSError as e:
            print(f"[WARNING] Could not save: {e}")

    # ----- console -----
    def log(self, text):
        self.console_history = (self.console_history + [text])[-15:]

    def execute_console_command(self, cmd_text):
        parts = cmd_text.strip().split()
        if not parts:
            return
        self.log(f"> {cmd_text}")
        self.command_history.append(cmd_text)
        self.command_index = len(self.command_history)
        cmd, args = parts[0].lower(), parts[1:]
        world = self.world
        if cmd in CHEATS:
            setattr(self, cmd, not getattr(self, cmd))
            self.log(f"{cmd}: {'ON' if getattr(self, cmd) else 'OFF'}")
        elif cmd == "clear":
            self.console_history = []
        elif cmd == "help":
            self.log("Commands: " + ", ".join(COMMANDS))
        elif cmd == "fps":
            self.show_fps = not self.show_fps
        elif world is None:
            self.log("No level loaded")
        elif cmd == "give":
            for name in ORDER:
                world.player.give_weapon(name)
            for kind, amount in MAX_AMMO.items():
                world.player.give_ammo(kind, amount)
            world.player.hp, world.player.armor = world.player.max_health, 100
            world.player.keys.update(("blue", "red", "yellow"))
            self.log("All weapons, ammo and keycards given")
        elif cmd == "kill":
            for enemy in [e for e in world.enemies if e.alive and e.active]:
                enemy.on_damage(1e9, world)
            self.log("Active enemies removed")
        elif cmd == "pos":
            p = world.player
            self.log(f"{p.x:.1f}, {p.y:.1f}, {p.z:.1f}  yaw {p.yaw:.0f}")
        elif cmd == "restart":
            self.load_level(self.map_path, self.entry_state, save=False)
        elif cmd == "map" and args:
            name = args[0] if args[0].endswith(".mpf") else args[0] + ".mpf"
            full = name if os.path.dirname(name) else f"Maps/{name}"
            if os.path.exists(Settings.path(full)):
                self.load_level(full, save=False)
            else:
                self.log(f"Map not found: {full}")
        else:
            self.log(f"Unknown command: '{cmd}'")

    def _console_key(self, event):
        if event.key == pygame.K_RETURN:
            self.execute_console_command(self.console_input)
            self.console_input = ""
        elif event.key == pygame.K_BACKSPACE:
            self.console_input = self.console_input[:-1]
        elif event.key in (pygame.K_UP, pygame.K_DOWN) and self.command_history:
            step = -1 if event.key == pygame.K_UP else 1
            self.command_index = max(0, min(len(self.command_history), self.command_index + step))
            self.console_input = (self.command_history + [""])[self.command_index]
        elif event.key == pygame.K_TAB:
            matches = [c for c in COMMANDS if c.startswith(self.console_input)]
            if len(matches) == 1:
                self.console_input = matches[0] + " "
        elif event.unicode and event.unicode.isprintable():
            self.console_input += event.unicode

    # ----- main loop -----
    def run_game(self, map_path=None, resume=False):
        self._open_window()
        self.bindings = Settings.load_bindings(self.settings)
        self.kills, self.play_time = 0, 0.0
        save = load_save() if resume else None
        state = None
        if save:
            map_path, state = save["map"], save.get("player")
            self.kills, self.play_time = save.get("kills", 0), save.get("time", 0.0)
        if not self.load_level(map_path or self.default_map, state):
            return
        self.clock = pygame.time.Clock()
        self.paused = False
        self.running = True
        self._grab(True)
        self.just_unpaused = True
        while self.running:
            self.step(min(0.05, self.clock.tick(self.target_fps) / 1000.0))
            pygame.display.flip()
        self.world.dispose()
        self._grab(False)

    def step(self, dt):
        """One frame: events, simulation, drawing."""
        world = self.world
        for event in pygame.event.get():
            self._handle(event)
        if not self.running:
            return
        world = self.world
        player = world.player

        direction = 1 if self.show_console else -1
        self.console_anim_progress = max(0.0, min(1.0, self.console_anim_progress + direction * 5 * dt))
        for cheat in CHEATS:
            target = world if cheat == "notarget" else player
            setattr(target, cheat, getattr(self, cheat))

        dx, dy = pygame.mouse.get_rel()
        if not (self.paused or self.console_anim_progress or self.won) and player.alive:
            buttons = list(pygame.mouse.get_pressed())
            if self.just_unpaused:  # the click that closed a menu must not fire
                if buttons[0]:
                    buttons[0] = False
                else:
                    self.just_unpaused = False
            player.look(dx, dy)
            player.update(dt, world, pygame.key.get_pressed(), buttons)
            world.update(dt)
            self.play_time += dt
            if world.next_map is not None:
                self._advance()
        self.render()

    def _advance(self):
        world = self.world
        self.kills += world.kills
        next_map = world.next_map
        if next_map and os.path.exists(Settings.path(next_map)):
            self.load_level(next_map, world.player.snapshot())
        else:
            self.won = True
            self._grab(False)
            if os.path.exists(SAVE_FILE) and world.data.title:
                os.remove(SAVE_FILE)

    def _set_paused(self, paused):
        self.paused = paused
        self.just_unpaused = not paused
        self._grab(not paused)
        self.audio.play("menu")

    def _pause_labels(self):
        return [self.tr("resume"), self.tr("restart"), self.tr("exit")]

    def _handle(self, event):
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        dead = not self.world.player.alive
        if event.type == pygame.KEYDOWN and self.bindings["console"].matches(event):
            self.show_console = not self.show_console
            if not self.paused:
                self.just_unpaused = not self.show_console
                self._grab(not self.show_console)
        elif self.show_console:
            if event.type == pygame.KEYDOWN:
                self._console_key(event)
        elif self.won:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.running = False
        elif self.paused:
            if self.bindings["pause"].matches(event):
                self._set_paused(False)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                rects = self.hud.buttons(self._pause_labels())
                if rects[0].collidepoint(event.pos):
                    self._set_paused(False)
                elif rects[1].collidepoint(event.pos):
                    self.load_level(self.map_path, self.entry_state, save=False)
                    self._set_paused(False)
                elif rects[2].collidepoint(event.pos):
                    self.running = False
        elif self.bindings["pause"].matches(event):
            self._set_paused(True)
        elif dead:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self.load_level(self.map_path, self.entry_state, save=False)
        else:
            player = self.world.player
            if self.bindings["use"].matches(event):
                self.world.use()
            elif self.bindings["reload"].matches(event):
                player.reload(self.world)
            elif self.bindings["flashlight"].matches(event):
                self.flashlight = not self.flashlight
            elif event.type == pygame.KEYDOWN and pygame.K_1 <= event.key < pygame.K_1 + len(ORDER):
                player.select(ORDER[event.key - pygame.K_1])
            elif event.type == pygame.MOUSEWHEEL and event.y:
                player.cycle(-1 if event.y > 0 else 1)

    # ----- drawing -----
    def _lights(self):
        world, data = self.world, self.world.data
        for i in range(8):
            glDisable(GL_LIGHT0 + i)
        ambient = data.ambient if data.ambient is not None else self.ambient
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, [ambient, ambient, ambient, 1.0])
        sun = [data.sun, data.sun, data.sun * 0.95, 1.0]
        glEnable(GL_LIGHT0)
        glLightfv(GL_LIGHT0, GL_POSITION, [0.35, 1.0, 0.2, 0.0])
        glLightfv(GL_LIGHT0, GL_AMBIENT, [0.0, 0.0, 0.0, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE, sun)
        pulse = 1.0
        if world.alarm:
            pulse = 0.65 + 0.35 * abs((pygame.time.get_ticks() % 1400) / 700 - 1)
        eye = world.player.eye()
        nearest = sorted(data.lights, key=lambda l: sum((a - b) ** 2 for a, b in zip(l.position, eye)))[:6]
        for slot, light in enumerate(nearest, 1):
            light.apply(slot, pulse)
        count = 1 + len(nearest)
        if self.flashlight:
            forward = world.player.forward()
            Light([e + f * 2.5 for e, f in zip(eye, forward)], (0.9, 0.9, 0.8), 9).apply(count)
            count += 1
        return count

    def render(self):
        world, player = self.world, self.world.player
        data = world.data
        width, height = self.display_size
        glClearColor(*data.sky, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(22 if player.zoomed else self.fov, width / max(1, height), self.near_clip, self.far_clip)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        player.apply_camera(min(1.0, world.shake))

        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)
        glEnable(GL_FOG)
        glFogi(GL_FOG_MODE, GL_LINEAR)
        glFogfv(GL_FOG_COLOR, [*data.sky, 1.0])
        glFogf(GL_FOG_START, data.fog[0])
        glFogf(GL_FOG_END, data.fog[1])
        glPolygonMode(GL_FRONT_AND_BACK, GL_LINE if self.wireframe else GL_FILL)

        lights = self._lights()
        if self.shader:
            self.shader.use(lights)
        world.draw()

        if player.alive and player.current and not player.zoomed:  # weapon is drawn on top of the world
            glClear(GL_DEPTH_BUFFER_BIT)
            glPushMatrix()
            glLoadIdentity()
            glMatrixMode(GL_PROJECTION)
            glPushMatrix()
            glLoadIdentity()
            gluPerspective(60, width / max(1, height), 0.05, 10)
            glMatrixMode(GL_MODELVIEW)
            if self.shader:
                self.shader.use(1, 0.25)
            glDisable(GL_FOG)
            sway = pygame.math.Vector2(0.012, 0).rotate_rad(player.bob)
            draw_view_model(player.current, (sway.x, -abs(sway.y)), player.kick,
                            1.0 if player.reloading else 0.0)
            glMatrixMode(GL_PROJECTION)
            glPopMatrix()
            glMatrixMode(GL_MODELVIEW)
            glPopMatrix()
        if self.shader:
            self.shader.stop()
        self._draw_overlay()

    def _draw_overlay(self):
        hud, tr, world = self.hud, self.tr, self.world
        width, height = self.display_size
        mouse = pygame.mouse.get_pos()
        hud.begin()
        prompt = None
        if world.use_target():
            prompt = self.settings.get("INPUT", "use", "E").upper()
        hud.draw_game(world, tr, prompt)
        if self.show_fps:
            hud.text(f"FPS: {int(self.clock.get_fps()) if hasattr(self, 'clock') else 0}",
                     20, height - 34 * hud.k, (0, 255, 255))
        if self.won:
            hud.quad(0, 0, width, height, (0, 0, 0), 0.82)
            minutes, seconds = divmod(int(self.play_time), 60)
            hud.text(tr("win"), width / 2, height * 0.62, (90, 255, 140), hud.title, "center")
            hud.text(f"{tr('kills')}: {self.kills}    {tr('time')}: {minutes}:{seconds:02d}",
                     width / 2, height * 0.5, font=hud.big, align="center")
            hud.text(tr("win_hint"), width / 2, height * 0.38, align="center")
        elif not world.player.alive:
            hud.quad(0, 0, width, height, (90, 0, 0), 0.65)
            hud.text(tr("dead"), width / 2, height * 0.56, (255, 60, 60), hud.title, "center")
            hud.text(tr("dead_hint"), width / 2, height * 0.44, align="center")
        if self.paused:
            hud.draw_menu(tr("paused"), self._pause_labels(), mouse)
        if self.console_anim_progress > 0:
            hud.draw_console(self.console_anim_progress, self.console_history, self.console_input)
        hud.end()


if __name__ == "__main__":
    MiniPyEngine().run_game(sys.argv[1] if len(sys.argv) > 1 else None)
    pygame.quit()
