import json, shutil, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, kurulum, sources
D = app.DATA = Path(sys.argv[2]) / "dayaniklilik"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
O, T = sources.offer, []; app.toast = lambda *a: T.append(a)
s = app.Store()
def put(*o): s.offers = {"GOG": list(o)}; s.rebuild()
deal = lambda: O("Alfa", "GOG", 5., 20., "https://a/")
free = lambda: O("Beta", "GOG", 0., 20., "https://b/", pct=100)
def age(days): app.save("seen.json", {k: t - days * 86400 for k, t in app.load("seen.json", {}).items()})
app.save("seen.json", [])
put(deal()); s.favs = {s.games[0]["id"]: {"title": "Alfa", "appid": None}}
put(deal(), free()); s.announce(); assert len(T) == 2, T
s.announce(); put(); s.announce(); put(deal(), free()); s.announce(); assert len(T) == 2, "kısa kesintide yeniden bildirmemeli"
age(60); s.announce(); assert len(T) == 2, "süren kampanya eskise de yeniden bildirilmemeli"
put(); age(60); s.announce(); put(deal(), free()); s.announce(); assert len(T) == 4, "aylar sonra tekrarlanan kampanya bildirilmeli"
app.save("seen.json", ["istek:x:50"]); assert list(s.seen()) == ["istek:x:50"]
# yenilenemeyen kaynak
s.updated["GOG"] = time.time() - 2 * 86400; s.rebuild(); assert len(s.games) == 2
s.updated["GOG"] = time.time() - 4 * 86400; s.rebuild(); assert not s.games
# bozulan dosya yedekten döner
app.save("claims.json", {"a": {"title": "x"}}); app.save("favs.json", {"b": {"title": "y"}})
for f in ("claims.json", "favs.json", "cache.json", "seen.json"): (D / f).write_bytes(b"\0" * 40)
n = app.Store(); assert n.claims == {"a": {"title": "x"}} and n.favs == {"b": {"title": "y"}}
# kurulum: yeni klasör yerine konamazsa eskisi geri gelir
real = kurulum.patiently; kurulum.patiently = lambda fn: real(fn, 0)
t = D / "Ganimet"; t.mkdir(); (t / "eski.txt").write_text("1")
try: kurulum.swap(D / "yok", t); raise SystemExit("hata beklenirdi")
except OSError: assert (t / "eski.txt").exists()
y = D / "Ganimet.yeni"; y.mkdir(); (y / "yeni.txt").write_text("1"); kurulum.swap(y, t); assert (t / "yeni.txt").exists()
# önceki yedeğin bir dosyasını başka program tutuyorsa güncelleme yine kurulur, kilit kalkınca yedekler silinir
import ctypes, opener, update
g = D / "kilit" / "Ganimet"; new = D / "kilit" / "new"; stuck = g.with_name("Ganimet.eski")
for d, text in ((g, "eski"), (new, "yeni"), (stuck, "cok eski")): d.mkdir(parents=True); (d / "Ganimet.exe").write_text(text)
runs = []; update.spawn = lambda exe, *a: runs.append((exe, a)); exe, sys.executable = sys.executable, str(new / "Ganimet.exe")
with open(stuck / "Ganimet.exe", "rb"): update.apply(g, 0, True)
assert (g / "Ganimet.exe").read_text() == "yeni" and (g.with_name("Ganimet.eski1") / "Ganimet.exe").read_text() == "eski" and runs == [(g / "Ganimet.exe", ("--hidden",))]
sys.executable, update.WORK = str(g / "Ganimet.exe"), D / "kilit" / "yok"; update.cleanup(); assert [x.name for x in g.parent.iterdir() if "eski" in x.name] == []
sys.executable = exe; stuck.mkdir(); (stuck / "a").write_text("1"); new.rename(g.with_name("Ganimet.yeni"))
with open(stuck / "a", "rb"): kurulum.swap(g.with_name("Ganimet.yeni"), g)
assert (g / "Ganimet.exe").exists() and stuck.exists()
# açılan programa Ganimet'in DLL klasörü miras kalmaz, sonra geri gelir
k, seen = ctypes.windll.kernel32, []
def where(): b = ctypes.create_unicode_buffer(999); k.GetDllDirectoryW(999, b); return b.value
k.SetDllDirectoryW(str(D)); opener.webbrowser.open = opener.os.startfile = lambda u: seen.append(where()); opener.installed = lambda s: True
opener.open_link("https://store.steampowered.com/app/1"); opener.open_link("https://a.example/"); assert seen == ["", ""] and where() == str(D), seen
k.SetDllDirectoryW(None)
# tarama sürerken kapanış beklemez
code = "import sys,threading,time; sys.path.insert(0,sys.argv[1]); import app\nfrom concurrent.futures import ThreadPoolExecutor as E\ndef f():\n  with E(2) as x: list(x.map(time.sleep,[30,30]))\nthreading.Thread(target=f,daemon=True).start(); time.sleep(.3); app.leave()"
t0 = time.time(); assert subprocess.run([sys.executable, "-B", "-c", code, sys.argv[1]], timeout=25).returncode == 0 and time.time() - t0 < 20
print("dayaniklilik TAMAM")
# güncellemeden sonraki ilk açılışta mağazalar beklemeden yeniden taranır, eldeki liste o sırada görünür
now = time.time(); old = {"GOG": [sources.offer("Eski", "GOG", 5., 10., "https://e/")]}
for version, due in (("0.0.1", True), (app.VERSION, False)):
    app.save("cache.json", {"version": version, "offers": old, "updated": {"GOG": now, "Kalkan kaynak": now}, "rate": 1})
    n = app.Store(); assert (now - n.updated["GOG"] > app.SOURCES["GOG"][1]) is due and [g["title"] for g in n.games] == ["Eski"]
n.persist(); assert app.load("cache.json", {})["version"] == app.VERSION
print("surum degisince tarama TAMAM")
