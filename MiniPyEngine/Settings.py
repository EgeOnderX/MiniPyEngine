"""Config and path handling. Every path is relative to the engine folder, not the CWD."""
import configparser
import os

import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def path(*parts):
    joined = os.path.join(*parts)
    return joined if os.path.isabs(joined) else os.path.join(BASE_DIR, joined)


def _find_config():
    # Config.cfg / config.cfg: Linux is case sensitive, so search instead of guessing.
    for name in os.listdir(BASE_DIR):
        if name.lower() == "config.cfg":
            return os.path.join(BASE_DIR, name)
    return os.path.join(BASE_DIR, "Config.cfg")


class Settings:
    def __init__(self):
        self.file = _find_config()
        self.parser = configparser.ConfigParser()
        try:
            self.parser.read(self.file, encoding="utf-8")
        except configparser.Error as e:
            print(f"[WARNING] Config could not be read: {e}")

    def get(self, section, key, fallback):
        """Returns the value converted to the type of `fallback`."""
        try:
            if isinstance(fallback, bool):
                return self.parser.getboolean(section, key, fallback=fallback)
            if isinstance(fallback, int):
                return int(float(self.parser.get(section, key, fallback=fallback)))
            if isinstance(fallback, float):
                return float(self.parser.get(section, key, fallback=fallback))
            return self.parser.get(section, key, fallback=fallback).strip()
        except ValueError:
            return fallback

    def set(self, section, key, value):
        if not self.parser.has_section(section):
            self.parser.add_section(section)
        if isinstance(value, bool):
            value = "true" if value else "false"
        self.parser.set(section, key, str(value))
        try:
            with open(self.file, "w", encoding="utf-8") as f:
                self.parser.write(f)
        except OSError as e:
            print(f"[WARNING] Config could not be saved: {e}")


DEFAULT_KEYS = {
    "forward": "W", "backward": "S", "left": "A", "right": "D",
    "run": "LSHIFT", "jump": "SPACE", "crouch": "LCTRL",
    "use": "E", "reload": "R", "flashlight": "F",
    "shoot": "MOUSE1", "zoom": "MOUSE3",
    "console": "F3", "pause": "ESC",
}

_ALIASES = {
    "LSHIFT": "left shift", "RSHIFT": "right shift", "LCTRL": "left ctrl",
    "RCTRL": "right ctrl", "LALT": "left alt", "RALT": "right alt", "ESC": "escape",
}


def event_binding(event):
    """Turns a key or mouse press into the string stored in the config."""
    if event.type == pygame.MOUSEBUTTONDOWN:
        return f"MOUSE{event.button}" if event.button in (1, 2, 3) else None
    if event.type == pygame.KEYDOWN:
        name = pygame.key.name(event.key)
        for short, long_name in _ALIASES.items():
            if name == long_name:
                return short
        return name.upper() or None
    return None


class Binding:
    def __init__(self, text, default):
        self.mouse = None
        self.key = None
        if not self._parse(text):
            self._parse(default)

    def _parse(self, text):
        text = (text or "").strip().upper()
        if text.startswith("MOUSE") and text[5:] in ("1", "2", "3"):
            self.mouse = int(text[5:]) - 1
            return True
        try:
            self.key = pygame.key.key_code(_ALIASES.get(text, text.lower()))
            return True
        except ValueError:
            return False

    def held(self, keys, buttons):
        return buttons[self.mouse] if self.mouse is not None else keys[self.key]

    def matches(self, event):
        if event.type == pygame.KEYDOWN:
            return self.key == event.key
        if event.type == pygame.MOUSEBUTTONDOWN:
            return self.mouse is not None and event.button == self.mouse + 1
        return False


def load_bindings(settings):
    return {a: Binding(settings.get("INPUT", a, d), d) for a, d in DEFAULT_KEYS.items()}
