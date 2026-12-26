"""In-game strings. Map files refer to these keys (msg=..., objective=...)."""

_UI = {
    #                en, tr, dt, cn
    "paused": ("PAUSED", "DURAKLATILDI", "PAUSE", "暂停"),
    "resume": ("Resume", "Devam Et", "Fortsetzen", "继续"),
    "restart": ("Restart Level", "Bölümü Yeniden Başlat", "Level neu starten", "重新开始"),
    "exit": ("Exit to Menu", "Menüye Dön", "Zum Menü", "返回菜单"),
    "dead": ("YOU DIED", "ÖLDÜN", "DU BIST TOT", "你死了"),
    "dead_hint": ("Press ENTER to retry", "Tekrar denemek için ENTER", "ENTER: erneut versuchen", "按回车重试"),
    "win": ("MISSION COMPLETE", "GÖREV TAMAMLANDI", "MISSION ERFÜLLT", "任务完成"),
    "win_hint": ("Press ENTER for the menu", "Menü için ENTER", "ENTER: Menü", "按回车返回菜单"),
    "kills": ("Kills", "Öldürülen", "Abschüsse", "击杀"),
    "time": ("Time", "Süre", "Zeit", "时间"),
    "use": ("Use", "Kullan", "Benutzen", "使用"),
    "health": ("Health", "Can", "Gesundheit", "生命"),
    "armor": ("Armor", "Zırh", "Rüstung", "护甲"),
    "objective": ("Objective", "Görev", "Ziel", "目标"),
    "reloading": ("Reloading...", "Şarjör değiştiriliyor...", "Nachladen...", "装填中..."),
    "locked": ("It is locked.", "Kilitli.", "Verschlossen.", "已锁定"),
    "ammo_pistol": ("pistol ammo", "tabanca mermisi", "Pistolenmunition", "手枪弹药"),
    "ammo_shell": ("shells", "fişek", "Schrotpatronen", "霰弹"),
    "ammo_rifle": ("rifle ammo", "tüfek mermisi", "Gewehrmunition", "步枪弹药"),
    "ammo_sniper": ("sniper rounds", "keskin nişancı mermisi", "Scharfschützenmunition", "狙击弹药"),
    "weapon_wrench": ("Wrench", "İngiliz Anahtarı", "Schraubenschlüssel", "扳手"),
    "weapon_pistol": ("Pistol", "Tabanca", "Pistole", "手枪"),
    "weapon_shotgun": ("Shotgun", "Pompalı", "Schrotflinte", "霰弹枪"),
    "weapon_rifle": ("Rifle", "Tüfek", "Gewehr", "步枪"),
    "weapon_sniper": ("Sniper", "Keskin Nişancı", "Scharfschützengewehr", "狙击枪"),
    "need_card_blue": ("Blue keycard required.", "Mavi kart gerekli.", "Blaue Karte nötig.", "需要蓝色门卡"),
    "need_card_red": ("Red keycard required.", "Kırmızı kart gerekli.", "Rote Karte nötig.", "需要红色门卡"),
    "need_card_yellow": ("Yellow keycard required.", "Sarı kart gerekli.", "Gelbe Karte nötig.", "需要黄色门卡"),
    "got_card_blue": ("Blue keycard", "Mavi kart alındı", "Blaue Karte", "蓝色门卡"),
    "got_card_red": ("Red keycard", "Kırmızı kart alındı", "Rote Karte", "红色门卡"),
    "got_card_yellow": ("Yellow keycard", "Sarı kart alındı", "Gelbe Karte", "黄色门卡"),
}

# Story of the sample game "Kuvars" (other languages fall back to English).
_STORY = {
    "title1": ("Chapter 1: Morning Shift", "Bölüm 1: Sabah Vardiyası"),
    "title2": ("Chapter 2: Service Tunnels", "Bölüm 2: Bakım Tünelleri"),
    "title3": ("Chapter 3: Surface", "Bölüm 3: Yüzey"),
    "intro": ("You are late! The crystal sample is waiting in the test chamber.",
              "Geciktin! Kristal numunesi test odasında bekliyor."),
    "obj_chamber": ("Go to the test chamber", "Test odasına git"),
    "obj_start": ("Press the button to start the experiment", "Deneyi başlatmak için düğmeye bas"),
    "disaster": ("RESONANCE OVERLOAD! Something is coming through!",
                 "REZONANS AŞIRI YÜKLENDİ! İçeriden bir şeyler geliyor!"),
    "obj_escape": ("Find a way out. Take the wrench!", "Bir çıkış bul. İngiliz anahtarını al!"),
    "radio1": ("Radio: Anyone alive? Get to the service lift!",
               "Telsiz: Yaşayan var mı? Servis asansörüne gelin!"),
    "obj_card": ("Find the blue keycard", "Mavi kartı bul"),
    "toxic": ("The coolant is leaking. Jump across the crates.", "Soğutma sıvısı sızmış. Sandıkların üstünden atla."),
    "obj_lift": ("Reach the lift to the surface", "Yüzeye çıkan asansöre ulaş"),
    "radio2": ("Radio: The army is not here to rescue us. Be careful.",
               "Telsiz: Ordu bizi kurtarmaya gelmedi. Dikkatli ol."),
    "obj_yard": ("Cross the yard and find the red keycard", "Avluyu geç ve kırmızı kartı bul"),
    "obj_core": ("Destroy the creature that holds the rift open", "Yarığı açık tutan yaratığı yok et"),
    "boss": ("THE CORE GUARDIAN", "ÇEKİRDEK BEKÇİSİ"),
    "obj_leave": ("The rift is closing. Get out!", "Yarık kapanıyor. Çık buradan!"),
    "secret": ("You found a supply cache.", "Gizli bir depo buldun."),
}

_LANGS = ("en", "tr", "dt", "cn")


def translator(lang):
    index = _LANGS.index(lang) if lang in _LANGS else 0

    def tr(key):
        if key in _UI:
            return _UI[key][index]
        if key in _STORY:
            return _STORY[key][1 if index == 1 else 0]
        return key  # unknown keys are shown as written, so maps may use plain text

    return tr
