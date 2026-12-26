import subprocess
import sys

import pygame

import Settings
from Engine import MiniPyEngine, load_save

button_texts = {
    "tr": {
        "btn_gamemaker": "Oyun Yapıcı",
        "btn_startgame": "Oyunu Başlat",
        "btn_settings": "Ayarlar",
        "btn_about": "Hakkında",
        "btn_exit": "Çıkış",
        "btn_back": "Geri",
        "btn_sens": "Hassasiyet",
        "title_settings": "Ayarlar",
        "title_about": "Hakkında",
        "btn_res": "Çözünürlük",
        "btn_vsync": "VSync",
        "btn_fps": "Maks FPS",
        "btn_lang": "Dil",
        "btn_render_mode": "Render Modu"
    },
    "dt": {
        "btn_gamemaker": "Spielersteller",
        "btn_startgame": "Spiel Starten",
        "btn_settings": "Einstellungen",
        "btn_about": "Über",
        "btn_exit": "Beenden",
        "btn_back": "Zurück",
        "btn_sens": "Empfindlichkeit",
        "title_settings": "Einstellungen",
        "title_about": "Über",
        "btn_res": "Auflösung",
        "btn_vsync": "VSync",
        "btn_fps": "Max FPS",
        "btn_lang": "Sprache",
        "btn_render_mode": "Render-Modus"
    },
    "en": {
        "btn_gamemaker": "Game Maker",
        "btn_startgame": "Start Game",
        "btn_settings": "Settings",
        "btn_about": "About",
        "btn_exit": "Exit",
        "btn_back": "Back",
        "btn_sens": "Sensitivity",
        "title_settings": "Settings",
        "title_about": "About",
        "btn_res": "Resolution",
        "btn_vsync": "VSync",
        "btn_fps": "Max FPS",
        "btn_lang": "Language",
        "btn_render_mode": "Render Mode"
    },
    "cn": {
        "btn_gamemaker": "游戏制作",
        "btn_startgame": "开始游戏",
        "btn_settings": "设置",
        "btn_about": "关于",
        "btn_exit": "退出",
        "btn_back": "返回",
        "btn_sens": "灵敏度",
        "title_settings": "设置",
        "title_about": "关于",
        "btn_res": "分辨率",
        "btn_vsync": "VSync",
        "btn_fps": "最大 FPS",
        "btn_lang": "语言",
        "btn_render_mode": "渲染模式"
    }
}

lang_display_names = {
    "en": "English",
    "tr": "Türkçe",
    "dt": "Deutsch",
    "cn": "中文"
}

EXTRA_TEXTS = {
    "tr": {"btn_continue": "Devam Et", "btn_fullscreen": "Tam Ekran", "btn_fov": "Görüş Açısı", "press_key": "Bir tuşa basın (ESC: iptal)"},
    "dt": {"btn_continue": "Fortsetzen", "btn_fullscreen": "Vollbild", "btn_fov": "Sichtfeld", "press_key": "Taste drücken (ESC: Abbruch)"},
    "en": {"btn_continue": "Continue", "btn_fullscreen": "Fullscreen", "btn_fov": "Field of View", "press_key": "Press a key (ESC cancels)"},
    "cn": {"btn_continue": "继续游戏", "btn_fullscreen": "全屏", "btn_fov": "视野", "press_key": "请按键（ESC 取消）"},
}
for _lang, _texts in EXTRA_TEXTS.items():
    button_texts[_lang].update(_texts)

RESOLUTIONS = [(800, 600), (1024, 768), (1280, 720), (1366, 768), (1600, 900),
               (1920, 1080), (2560, 1440), (3840, 2160)]
FPS_OPTIONS = [60, 75, 120, 144, 240, 0]
FOV_OPTIONS = [65, 75, 85, 95]
FONT_NAMES = ["Arial", "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Segoe UI", "DejaVu Sans"]


def get_txt(key, lang):
    lang_dict = button_texts.get(lang, button_texts["en"])
    return lang_dict.get(key, button_texts["en"].get(key, key))


def draw_ui_button(screen, text, font, rect, mouse_pos, is_waiting=False, align="left"):
    is_hovered = rect.collidepoint(mouse_pos)
    button_surface = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    
    bg_color = (255, 255, 255, 0)
    if is_waiting:
        bg_color = (255, 100, 100, 180)
    elif is_hovered:
        bg_color = (255, 220, 0, 180)

    pygame.draw.rect(button_surface, bg_color, button_surface.get_rect(), border_radius=12)

    label = font.render(text, True, (255, 255, 255))
    if align == "left":
        text_rect = label.get_rect(midleft=(20, rect.height // 2))
    else:
        text_rect = label.get_rect(center=(rect.width // 2, rect.height // 2))
        
    button_surface.blit(label, text_rect)
    screen.blit(button_surface, rect.topleft)
    return is_hovered

def draw_slider(screen, rect, value, min_val, max_val, font, label_text, is_hovered):
    slider_surface = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    bg_color = (255, 220, 0, 100) if is_hovered else (255, 255, 255, 30)
    pygame.draw.rect(slider_surface, bg_color, slider_surface.get_rect(), border_radius=12)
    screen.blit(slider_surface, rect.topleft)

    txt = f"{label_text}: {value}"
    label = font.render(txt, True, (255, 255, 255))
    screen.blit(label, (rect.x + 15, rect.y + 6))

    track_x = rect.x + 15
    track_y = rect.y + rect.height - 12
    track_w = rect.width - 30
    
    pygame.draw.line(screen, (150, 150, 150), (track_x, track_y), (track_x + track_w, track_y), 4)

    ratio = (value - min_val) / float(max_val - min_val)
    knob_x = track_x + int(ratio * track_w)
    
    pygame.draw.line(screen, (255, 220, 0), (track_x, track_y), (knob_x, track_y), 4)
    pygame.draw.circle(screen, (255, 255, 255), (knob_x, track_y), 7)

class Menu:
    def __init__(self):
        pygame.init()
        self.settings = Settings.Settings()
        self.state = "MAIN"
        self.running = True
        self.waiting_for_key = None
        self.dragging = False
        self.scroll = 0
        self.click = None
        self.released = False
        try:
            self.about_lines = open(Settings.path("About"), encoding="utf-8").read().splitlines()
        except OSError as e:
            self.about_lines = [f"About: {e}"]
        self.open_window()

    def open_window(self):
        """(Re)creates the 2D window; needed at start, after a game and on video changes."""
        pygame.display.quit()
        pygame.display.init()
        s = self.settings
        flags, size = 0, (s.get("ENGINE", "width", 1280), s.get("ENGINE", "height", 720))
        if s.get("ENGINE", "fullscreen", False):
            flags, size = pygame.FULLSCREEN, (0, 0)
        try:
            self.screen = pygame.display.set_mode(size, flags, vsync=int(s.get("ENGINE", "vsync", False)))
        except pygame.error:
            self.screen = pygame.display.set_mode(size, flags)
        pygame.display.set_caption(s.get("ENGINE", "title", "MiniPyEngine"))
        pygame.event.set_grab(False)
        pygame.mouse.set_visible(True)
        self.w, self.h = self.screen.get_size()
        k = max(0.7, min(1.0, self.h / 720))
        self.font = pygame.font.SysFont(FONT_NAMES, int(36 * k))
        self.small = pygame.font.SysFont(FONT_NAMES, int(21 * k))
        self.title_font = pygame.font.SysFont(FONT_NAMES, int(56 * k), bold=True)
        self.background = pygame.Surface((self.w, self.h))
        self.background.fill((25, 25, 35))
        try:
            image = pygame.image.load(Settings.path("Textures", "Main", "Main.png")).convert()
            self.background = pygame.transform.smoothscale(image, (self.w, self.h))
        except (pygame.error, FileNotFoundError) as e:
            print(f"[BG ERROR] {e}")

    @property
    def lang(self):
        lang = self.settings.get("ENGINE", "lang", "en")
        return lang if lang in lang_display_names else "en"

    def txt(self, key):
        return get_txt(key, self.lang)

    def play_click(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(Settings.path("Sounds", "Menu.mp3"))
            pygame.mixer.music.set_volume(0.15)
            pygame.mixer.music.play()
        except pygame.error as e:
            print(f"[AUDIO ERROR] {e}")

    def button(self, label, rect, align="left", waiting=False, font=None):
        draw_ui_button(self.screen, label, font or self.small, rect, pygame.mouse.get_pos(), waiting, align)
        if self.click and rect.collidepoint(self.click):
            self.click = None
            self.play_click()
            return True
        return False

    def heading(self, text):
        surface = self.title_font.render(text, True, (255, 255, 255))
        self.screen.blit(surface, (self.w // 2 - surface.get_width() // 2, 24))

    def handle_events(self):
        self.click, self.released = None, False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif self.waiting_for_key:
                if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    name = Settings.event_binding(event)
                    if name and name != "ESC":
                        self.settings.set("INPUT", self.waiting_for_key, name)
                    self.waiting_for_key = None
                    self.play_click()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.click = event.pos
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.released = True
            elif event.type == pygame.MOUSEWHEEL and self.state == "ABOUT":
                self.scroll -= event.y * 35
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.state = "MAIN"
                elif self.state == "ABOUT" and event.key in (pygame.K_UP, pygame.K_DOWN):
                    self.scroll += 35 if event.key == pygame.K_DOWN else -35

    def play(self, resume):
        try:
            MiniPyEngine().run_game(resume=resume)
        except Exception:  # keep the launcher alive if a level or driver fails
            import traceback
            traceback.print_exc()
        self.settings = Settings.Settings()
        self.open_window()

    def draw_main(self):
        items = ["btn_startgame", "btn_gamemaker", "btn_about", "btn_settings", "btn_exit"]
        if load_save():
            items.insert(0, "btn_continue")
        y = self.h // 2 - len(items) * 33
        for i, key in enumerate(items):
            if not self.button(self.txt(key), pygame.Rect(50, y + i * 66, 300, 58), font=self.font):
                continue
            if key == "btn_continue":
                self.play(resume=True)
            elif key == "btn_startgame":
                self.play(resume=False)
            elif key == "btn_gamemaker":
                subprocess.Popen([sys.executable, Settings.path("GameMaker.py")], cwd=Settings.BASE_DIR)
            elif key == "btn_about":
                self.state, self.scroll = "ABOUT", 0
            elif key == "btn_settings":
                self.state = "SETTINGS"
            else:
                self.running = False
            return

    def draw_about(self):
        self.heading(self.txt("title_about"))
        area = pygame.Rect(50, 110, self.w - 100, self.h - 210)
        line_height = 32
        self.scroll = max(0, min(self.scroll, len(self.about_lines) * line_height - area.height))
        self.screen.set_clip(area)
        for i, line in enumerate(self.about_lines):
            surface = self.small.render(line, True, (230, 230, 230))
            self.screen.blit(surface, (area.x + 20, area.y + i * line_height - self.scroll))
        self.screen.set_clip(None)

    def cycle(self, section, key, options, fallback):
        current = self.settings.get(section, key, fallback)
        index = options.index(current) + 1 if current in options else 0
        self.settings.set(section, key, options[index % len(options)])

    def draw_settings(self):
        self.heading(self.txt("title_settings"))
        s = self.settings
        size = (s.get("ENGINE", "width", 1280), s.get("ENGINE", "height", 720))
        fullscreen = s.get("ENGINE", "fullscreen", False)
        vsync = s.get("ENGINE", "vsync", False)
        fps = s.get("ENGINE", "fps", 144)
        shader = s.get("RENDER", "mode", "opengl_shader") == "opengl_shader"
        rows = [
            ("btn_res", f"{size[0]}x{size[1]}"),
            ("btn_fullscreen", "ON" if fullscreen else "OFF"),
            ("btn_render_mode", "OpenGL Shader" if shader else "Fixed Function"),
            ("btn_vsync", "ON" if vsync else "OFF"),
            ("btn_fps", "Unlimited" if fps == 0 else str(fps)),
            ("btn_fov", str(int(s.get("ENGINE", "fov", 75.0)))),
            ("btn_lang", lang_display_names[self.lang]),
        ]
        step = min(52, (self.h - 250) // 8)
        for i, (key, value) in enumerate(rows):
            if not self.button(f"{self.txt(key)}: {value}", pygame.Rect(40, 110 + i * step, 330, step - 6)):
                continue
            if key == "btn_res":
                index = RESOLUTIONS.index(size) + 1 if size in RESOLUTIONS else 0
                new = RESOLUTIONS[index % len(RESOLUTIONS)]
                s.set("ENGINE", "width", new[0])
                s.set("ENGINE", "height", new[1])
                self.open_window()
            elif key == "btn_fullscreen":
                s.set("ENGINE", "fullscreen", not fullscreen)
                self.open_window()
            elif key == "btn_render_mode":
                s.set("RENDER", "mode", "fixed_function" if shader else "opengl_shader")
            elif key == "btn_vsync":
                s.set("ENGINE", "vsync", not vsync)
            elif key == "btn_fps":
                self.cycle("ENGINE", "fps", FPS_OPTIONS, 144)
            elif key == "btn_fov":
                index = FOV_OPTIONS.index(int(s.get("ENGINE", "fov", 75.0))) + 1 \
                    if int(s.get("ENGINE", "fov", 75.0)) in FOV_OPTIONS else 0
                s.set("ENGINE", "fov", FOV_OPTIONS[index % len(FOV_OPTIONS)])
            else:
                self.cycle("ENGINE", "lang", list(lang_display_names), "en")
            return

        slider = pygame.Rect(40, 110 + len(rows) * step, 330, step - 4)
        value = max(1, min(100, s.get("ENGINE", "sensitivity", 40)))
        if self.click and slider.collidepoint(self.click):
            self.dragging, self.drag_value = True, value
        if self.dragging:
            ratio = (pygame.mouse.get_pos()[0] - slider.x - 15) / (slider.w - 30)
            value = self.drag_value = round(1 + max(0.0, min(1.0, ratio)) * 99)
            if self.released or not pygame.mouse.get_pressed()[0]:
                self.dragging = False
                s.set("ENGINE", "sensitivity", self.drag_value)
        draw_slider(self.screen, slider, value, 1, 100, self.small, self.txt("btn_sens"),
                    slider.collidepoint(pygame.mouse.get_pos()))

        start_x = max(400, self.w // 2)
        column = (self.w - start_x - 10) // 2
        row_height = min(52, (self.h - 210) // ((len(Settings.DEFAULT_KEYS) + 1) // 2))
        for i, (action, default) in enumerate(Settings.DEFAULT_KEYS.items()):
            x, y = start_x + (i % 2) * column, 110 + (i // 2) * row_height
            label = self.small.render(action.capitalize(), True, (255, 255, 255))
            self.screen.blit(label, (x, y + 8))
            waiting = self.waiting_for_key == action
            text = "..." if waiting else s.get("INPUT", action, default)
            if self.button(text, pygame.Rect(x + 105, y, min(130, column - 110), row_height - 6), "center", waiting):
                self.waiting_for_key = action
        if self.waiting_for_key:
            hint = self.small.render(self.txt("press_key"), True, (255, 220, 0))
            self.screen.blit(hint, (start_x, self.h - 60))

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            self.handle_events()
            self.screen.blit(self.background, (0, 0))
            if self.state != "MAIN":
                shade = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
                shade.fill((0, 0, 0, 140))
                self.screen.blit(shade, (0, 0))
                if self.button(self.txt("btn_back"), pygame.Rect(40, self.h - 70, 150, 46), "center"):
                    self.state, self.waiting_for_key = "MAIN", None
            {"MAIN": self.draw_main, "ABOUT": self.draw_about, "SETTINGS": self.draw_settings}[self.state]()
            pygame.display.flip()
            clock.tick(60)
        pygame.quit()


def main():
    Menu().run()


if __name__ == "__main__":
    main()
