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
# tarama sürerken kapanış beklemez
code = "import sys,threading,time; sys.path.insert(0,sys.argv[1]); import app\nfrom concurrent.futures import ThreadPoolExecutor as E\ndef f():\n  with E(2) as x: list(x.map(time.sleep,[30,30]))\nthreading.Thread(target=f,daemon=True).start(); time.sleep(.3); app.leave()"
t0 = time.time(); assert subprocess.run([sys.executable, "-B", "-c", code, sys.argv[1]], timeout=25).returncode == 0 and time.time() - t0 < 20
print("dayaniklilik TAMAM")
