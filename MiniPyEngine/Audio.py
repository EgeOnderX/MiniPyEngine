"""Sound effects synthesised with numpy (no extra files) plus the bundled mp3s."""
import os

import numpy as np
import pygame

import Settings

# name: (seconds, start Hz, end Hz, noise mix, volume)
_RECIPES = {
    "wrench": (0.12, 300, 90, 0.5, 0.35), "shotgun": (0.45, 120, 40, 0.85, 0.6),
    "sniper": (0.6, 200, 30, 0.75, 0.6), "enemy_shot": (0.18, 220, 60, 0.7, 0.3),
    "explode": (1.1, 90, 25, 0.8, 0.8), "hurt": (0.2, 220, 110, 0.2, 0.4),
    "die": (0.5, 260, 50, 0.35, 0.35), "growl": (0.55, 110, 70, 0.3, 0.3),
    "chirp": (0.18, 900, 1500, 0.1, 0.25), "roar": (1.2, 100, 45, 0.4, 0.7),
    "radio": (0.2, 700, 700, 0.5, 0.2), "pickup": (0.18, 500, 1100, 0.0, 0.3),
    "door": (0.8, 70, 110, 0.4, 0.3), "button": (0.08, 600, 600, 0.0, 0.3),
    "denied": (0.25, 160, 130, 0.0, 0.3), "reload": (0.15, 1200, 300, 0.6, 0.2),
    "empty": (0.05, 1500, 1500, 0.3, 0.2), "break": (0.3, 180, 70, 0.8, 0.4),
    "teleport": (0.6, 200, 1600, 0.15, 0.25), "fireball": (0.4, 400, 150, 0.4, 0.35),
    "hit": (0.06, 800, 400, 0.4, 0.25),
}


class Audio:
    def __init__(self):
        self.sounds = {}
        self.enabled = pygame.mixer.get_init() is not None
        if not self.enabled:
            return
        rate, _, channels = pygame.mixer.get_init()
        pygame.mixer.set_num_channels(16)
        rng = np.random.default_rng(1)
        for name, (seconds, f0, f1, mix, volume) in _RECIPES.items():
            n = int(rate * seconds)
            phase = 2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / rate
            noise = rng.uniform(-1, 1, n)
            if f0 < 400:  # soften noise for low pitched effects
                noise = np.convolve(noise, np.ones(8) / 8, "same") * 2
            wave = np.sin(phase) * (1 - mix) + noise * mix
            envelope = np.linspace(1, 0, n) ** 2 * np.minimum(1, np.arange(n) / (rate * 0.004))
            data = (np.clip(wave * envelope * volume, -1, 1) * 32767).astype(np.int16)
            if channels > 1:
                data = np.repeat(data[:, None], channels, axis=1)
            try:
                self.sounds[name] = pygame.sndarray.make_sound(np.ascontiguousarray(data))
            except (pygame.error, ValueError) as e:
                print(f"[AUDIO] {name}: {e}")
        for name, filename, volume in (("pistol", "Shot.mp3", 0.3), ("rifle", "Shot.mp3", 0.2),
                                       ("menu", "Menu.mp3", 0.2)):
            full = Settings.path("Sounds", filename)
            if os.path.exists(full):
                try:
                    self.sounds[name] = pygame.mixer.Sound(full)
                    self.sounds[name].set_volume(volume)
                except pygame.error as e:
                    print(f"[AUDIO] {filename}: {e}")

    def play(self, name, distance=0.0):
        sound = self.sounds.get(name)
        if sound and distance < 45:
            channel = sound.play()
            if channel:
                channel.set_volume(max(0.05, 1.0 - distance / 45.0))
