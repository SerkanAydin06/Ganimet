import json, os, shutil, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, kaldir, sources
D = app.DATA = Path(sys.argv[2]) / "tasima"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
app.account.wishlist_offers = lambda ids: []; sources.steam_assets = lambda ids: {}
s = app.STORE = app.Store(); app.ARGS.port = 8794
srv = app.Server(("127.0.0.1", 8794), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None, **h):
    r = urllib.request.Request("http://127.0.0.1:8794" + path, body, h)
    try:
        with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
A, B, C = "a" * 12, "b" * 12, "c" * 12
s.account = {"steamid": "GIZLI", "name": "GIZLI", "avatar": "", "key": "GIZLI"}
s.favs = {A: {"title": "Alfa", "appid": 5, "target": 3.5}}; s.claims = {B: {"title": "Beta", "appid": None, "store": "GOG", "url": "https://g/", "worth": 10.0, "img": "", "thumb": "", "at": 1700000000}}
s.settings["remind"] = 12
raw = json.dumps(call("/api/backup")[1]).encode(); assert b"GIZLI" not in raw, "hesap yedege girmemeli"
s.account = {}; s.favs = {A: {"title": "Alfa", "appid": 5}}; s.claims = {}; s.settings = dict(app.SETTINGS)
assert call("/api/restore", raw) == (200, {"favs": 0, "claims": 1})
assert s.claims[B]["worth"] == 10 and s.settings["remind"] == 12 and app.Store().claims == s.claims and "target" not in s.favs[A]
s.favs = {}; assert call("/api/restore", raw)[1]["favs"] == 1 and s.favs[A]["target"] == 3.5
bad = {"app": "Ganimet", "favs": {"../x": {"title": "t"}, C: {"title": 5}}, "settings": {"remind": 7, "x": 1},
       "claims": {C: {"title": "Kotu", "url": "javascript:1", "img": "http://x", "worth": float("nan"), "at": "1", "store": 4}}}
assert call("/api/restore", json.dumps(bad).encode())[0] == 200 and set(s.favs) == {A} and s.settings["remind"] == 12
assert s.claims[C] == {"title": "Kotu", "appid": None, "store": "", "url": "", "worth": 0, "img": "", "thumb": "", "at": 0}
for b in (b"", b"x", b"[]", b"{}", b"[" * 100000): assert call("/api/restore", b)[0] == 400, b[:9]
assert call("/api/restore", raw, Origin="https://evil.example")[0] == 403
# fragman: Steam'de olmayan, yetiskin ve normal oyun
data = {"success": True, "data": {"short_description": "A &amp; B", "screenshots": [{"path_thumbnail": "https://t", "path_full": "https://f"}], "movies": [{"name": "M", "hls_h264": "https://h", "highlight": True}], "content_descriptors": {"ids": [2]}}}
sources.fetch = lambda url, r=0: {"items": [{"id": 9, "name": "Alfa™"}]} if "storesearch" in url else {"9": data}
m = call("/api/media?title=Alfa")[1]["media"]; assert m["video"]["hls"] == "https://h" and len(m["shots"]) == 1 and m["desc"] == "A & B"
data["data"]["content_descriptors"]["ids"] = [3]; m = sources.media("x", 9); assert not m["shots"] and not m["video"]
assert sources.media("Baska") is None; sources.fetch = lambda url, r=0: {"9": {"success": False}}; assert sources.media("x", 9) is None
# kaldirma: yalnizca Ganimet'in dosyalari gider, kullanicinin koydugu dosya kalir
def fake(name):
    t = D / name; (t / "_internal").mkdir(parents=True); (t / "Ganimet.exe").write_text("x"); (t / "_internal/a.dll").write_text("x"); return t
one, two, data_dir = fake("Bir & %TEMP% [1]"), fake("Iki"), D / "veri"; data_dir.mkdir(); (data_dir / "favs.json").write_text("{}"); (two / "tatil.jpg").write_text("x")
p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1)"])
jobs = [kaldir.delete_files(one, p.pid, data_dir), kaldir.delete_files(two, p.pid)]
for j in jobs: assert j.wait(60) == 0
assert not one.exists() and not data_dir.exists() and [f.name for f in two.iterdir()] == ["tatil.jpg"]
try: kaldir.delete_files(D, 1); raise SystemExit("hata beklenirdi")
except RuntimeError: pass
print("tasima ve kaldirma TAMAM")
