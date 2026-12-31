"""Ganimet masaüstü uygulaması: kendi penceresi, tepsi simgesi ve Windows bağlantıları."""
import ctypes
import json
import os
import sys
import threading
import time
import urllib.request
import winreg

import app
import kaldir
import opener
import update

ADDRESS = f"http://127.0.0.1:{app.PORT}"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
FROZEN = getattr(sys, "frozen", False)
ICON = app.ROOT / "icon.ico"
UPDATE_EVERY = 3600
OPENING = 90            # pencere açılalı bu kadar saniye geçmediyse güncelleme sormadan kurulur
RECHECK = 600           # pencere yeniden gösterilince bu kadar eski denetim tazelenir
UPDATING = threading.Lock()     # düğme ile kendiliğinden kurulum aynı ana denk gelirse ikincisi boş yere hata yazmasın
CAPTION = {"dark": (0x11141F, 0xF4F2EC), "light": (0xECEEF3, 0x171B29)}


def show_running():
    """Açık bir Ganimet varsa onun penceresini öne getirir."""
    try:
        req = urllib.request.Request(ADDRESS + "/api/show", b"", method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


def set_value(path, name, value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def register():
    """Bildirimler "Ganimet" adıyla gelsin ve tıklanınca uygulamayı açsın."""
    exe = sys.executable
    set_value(rf"Software\Classes\AppUserModelId\{app.APP_ID}", "DisplayName", "Ganimet")
    set_value(rf"Software\Classes\AppUserModelId\{app.APP_ID}", "IconUri", str(app.WEB / "icon.png"))
    set_value(r"Software\Classes\ganimet", "", "URL:Ganimet")
    set_value(r"Software\Classes\ganimet", "URL Protocol", "")
    set_value(r"Software\Classes\ganimet\shell\open\command", "", f'"{exe}"')
    kaldir.register(exe)


def autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, "Ganimet")[0] == f'"{sys.executable}" --hidden'
    except OSError:
        return False


def toggle_autostart():
    if autostart():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, "Ganimet")
    else:
        set_value(RUN_KEY, "Ganimet", f'"{sys.executable}" --hidden')


def work_area():
    """Birincil ekranın görev çubuğu dışındaki alanı, ölçeklenmiş piksel olarak."""
    r = (ctypes.c_long * 4)()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    scale = ctypes.windll.user32.GetDpiForSystem() / 96
    return int((r[2] - r[0]) / scale), int((r[3] - r[1]) / scale)


class Desktop:
    def __init__(self, server, hidden):
        import pystray
        import webview
        from PIL import Image

        self.server, self.webview, self.quitting = server, webview, False
        self.visible, self.opened = not hidden, time.time()
        self.prefs = app.load("window.json", {})
        wide, tall = work_area()
        self.window = webview.create_window(
            "Ganimet", ADDRESS + "/?app=1", js_api=Bridge(self), hidden=hidden,
            width=min(self.prefs.get("width", 1440), wide), height=min(self.prefs.get("height", 900), tall),
            min_size=(min(760, wide), min(480, tall)), maximized=bool(self.prefs.get("maximized")) and not hidden,
            background_color="#%06x" % CAPTION.get(self.prefs.get("theme"), CAPTION["dark"])[0])
        self.window.events.closing += self.on_closing
        self.window.events.shown += lambda: self.paint(self.prefs.get("theme", "dark"))
        app.HOOKS["show"], app.HOOKS["quit"] = self.show, self.quit
        app.HOOKS["update"], app.HOOKS["open"] = self.update, opener.open_link
        app.HOOKS["play"] = opener.play
        self.check = threading.Event()
        if FROZEN:
            app.HOOKS["check"] = self.request_check
            app.HOOKS["autostart"], app.HOOKS["toggle_autostart"] = autostart, toggle_autostart
        item = pystray.MenuItem
        self.tray = pystray.Icon("Ganimet", Image.open(ICON), "Ganimet", pystray.Menu(
            item("Ganimet’i aç", lambda: self.show(), default=True),
            item("Mağazaları şimdi tara", lambda: threading.Thread(target=app.STORE.refresh, args=(True,), daemon=True).start()),
            item("Windows ile başlat", lambda: toggle_autostart(), checked=lambda _: autostart(), visible=FROZEN),
            pystray.Menu.SEPARATOR,
            item("Çıkış", lambda: self.quit())))

    def run(self):
        self.tray.run_detached()
        if FROZEN:
            threading.Thread(target=self.watch_updates, daemon=True).start()
        self.webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        self.webview.start(private_mode=False, storage_path=str(app.DATA / "webview"), icon=str(ICON))
        self.tray.stop()
        self.server.shutdown()

    def watch_updates(self):
        """Yeni sürümü sessizce indirir; açılışta ya da pencere kapalıyken kendiliğinden kurar."""
        time.sleep(3)
        update.cleanup()
        self.tell_updated()
        checked = 0
        while not self.quitting:
            asked = self.check.is_set()
            self.check.clear()
            if not app.UPDATE["ready"] and (asked or time.time() - checked > UPDATE_EVERY):
                checked = time.time()
                app.UPDATE["state"] = "checking"
                try:
                    app.UPDATE["ready"] = update.fetch()
                    app.UPDATE["state"] = "current"
                except Exception as e:
                    app.UPDATE["state"] = "error"
                    print("Güncelleme denetlenemedi:", e, file=sys.stderr)
                app.UPDATE["checked"] = time.time()
            if app.UPDATE["ready"] and (not self.visible or time.time() - self.opened < OPENING):
                if self.visible:        # pencerede "kuruluyor" yazısı görünsün
                    app.UPDATE["state"] = "installing"
                    time.sleep(4)
                self.update()
                if self.quitting:
                    return
            self.check.wait(5)

    def request_check(self):
        if not app.UPDATE["ready"]:
            app.UPDATE["state"] = "checking"
        self.check.set()

    def tell_updated(self):
        """Güncellemeden sonraki ilk açılışta bir kez haber verir."""
        if self.prefs.get("version") == app.VERSION:
            return
        self.prefs["version"] = app.VERSION
        app.save("window.json", self.prefs)
        if app.load("update.json", {}).get("version") == app.VERSION:
            app.toast("Ganimet güncellendi", f"Artık {app.VERSION} sürümünü kullanıyorsun.")

    def update(self):
        with UPDATING:
            if self.quitting:
                return
            try:
                if not update.staged():
                    raise OSError("inen dosyalar bulunamadı")
                update.begin(hidden=not self.visible)
            except OSError as e:        # virüs koruması dosyayı silmiş olabilir; pencere "kuruluyor" yazısında kalmasın
                print("Güncelleme başlatılamadı:", e, file=sys.stderr)
                app.UPDATE.update(ready=None, state="error")
                return
            self.quit()

    def show(self):
        if not self.visible:
            self.visible, self.opened = True, time.time()
            if FROZEN and time.time() - (app.UPDATE["checked"] or 0) > RECHECK:
                self.request_check()
        self.window.show()
        hwnd = self.handle()
        if hwnd:
            if ctypes.windll.user32.IsIconic(ctypes.c_void_p(hwnd)):
                self.window.restore()
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(hwnd))

    def quit(self):
        self.quitting = True
        self.window.destroy()

    def on_closing(self):
        """Çarpı pencereyi gizler; tarama ve bildirimler tepside sürer."""
        if not self.quitting:
            self.visible = False
            first = not self.prefs.get("told")
            big = bool(ctypes.windll.user32.IsZoomed(ctypes.c_void_p(self.handle())))
            self.prefs.update(maximized=big, told=True)
            if not big and not ctypes.windll.user32.IsIconic(ctypes.c_void_p(self.handle())):
                self.prefs.update(width=self.window.width, height=self.window.height)
            app.save("window.json", self.prefs)
            threading.Thread(target=self.window.hide, daemon=True).start()
            if first:
                app.toast("Ganimet arka planda çalışıyor", "Saatin yanındaki simgeden açabilir ya da tamamen kapatabilirsin.")
            return False
        return True

    def handle(self):
        try:
            return int(self.window.native.Handle.ToInt64())
        except AttributeError:
            return 0

    def paint(self, theme):
        """Windows başlık çubuğunu uygulamanın renklerine boyar."""
        self.prefs["theme"] = theme = theme if theme in CAPTION else "dark"
        hwnd = self.handle()
        if not hwnd:
            return
        swap = lambda c: (c & 0xFF) << 16 | c & 0xFF00 | c >> 16      # RGB -> BGR
        back, text = CAPTION[theme]
        for attr, value in ((20, int(theme == "dark")), (35, swap(back)), (34, swap(back)), (36, swap(text))):
            v = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(v), 4)


class Bridge:
    """Sayfanın pencereden isteyebildiği işler."""

    def __init__(self, desktop):
        self._desktop = desktop

    def theme(self, name):
        self._desktop.paint(name)
        app.save("window.json", self._desktop.prefs)

    def login(self):
        opener.browse(ADDRESS + "/auth/steam")     # şifre, adresi görünen gerçek tarayıcıda girilsin

    def save_backup(self):
        """Listeleri kullanıcının seçtiği dosyaya yazar; vazgeçerse False."""
        import webview
        path = self._desktop.window.create_file_dialog(webview.FileDialog.SAVE, save_filename="Ganimet-listelerim.json",
                                                       file_types=("Ganimet dosyası (*.json)",))
        if not path:
            return False
        app.Path(path if isinstance(path, str) else path[0]).write_text(json.dumps(app.STORE.backup(), ensure_ascii=False, indent=1), "utf-8")
        return True


def self_test():
    """Paket sağlam mı: pencere, tepsi ve sunucu parçaları yükleniyor ve sayfa geliyor mu. Kullanıcı verisine dokunmaz."""
    import tempfile
    import pystray
    import webview.platforms.winforms
    from PIL import Image
    with tempfile.TemporaryDirectory() as folder:
        app.DATA = app.Path(folder)
        Image.open(ICON).load()
        app.STORE = app.Store()
        server = app.Server(("127.0.0.1", 0), app.Handler)
        app.ARGS.port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for path in ("/", "/app.js", "/style.css", "/icon.svg", "/archivo-latin.woff2", "/archivo-latin-ext.woff2", "/api/status", "/api/games?view=takvim"):
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}{path}", timeout=10) as r:
                if r.status != 200 or not r.read():
                    raise RuntimeError(path)
        server.shutdown()


def main():
    if "--kontrol" in sys.argv:
        code = 1
        try:
            self_test()
            code = 0
        finally:        # penceresiz exe hata kutusu açıp beklemesin
            os._exit(code)
    if "--kaldir" in sys.argv and FROZEN:
        return kaldir.main()
    app.DATA.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None:
        log = app.DATA / "log.txt"
        big = log.exists() and log.stat().st_size > 1 << 20
        sys.stdout = sys.stderr = open(log, "w" if big else "a", encoding="utf-8", buffering=1)
    os.chdir(app.DATA)      # uygulama klasörü kilitlenmesin, güncelleme onu değiştirebilsin
    if "--apply" in sys.argv:
        i = sys.argv.index("--apply")
        return update.apply(sys.argv[i + 1], sys.argv[i + 2], "--hidden" in sys.argv)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app.APP_ID)
    server = app.start(app.PORT, notify=True, desktop=True)
    if not server:
        if not show_running():
            ctypes.windll.user32.MessageBoxW(None, f"Ganimet açılamadı: {app.PORT} numaralı bağlantı noktası başka bir programda.", "Ganimet", 0x10)
        return
    if FROZEN:
        if update.staged():     # önceki açılışta inen sürümü pencere gelmeden kur
            server.server_close()
            return update.begin("--hidden" in sys.argv)
        register()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Desktop(server, "--hidden" in sys.argv).run()
    app.leave()


if __name__ == "__main__":
    main()
