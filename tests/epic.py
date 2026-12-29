import json, os, shutil, sys, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, library, sources
D = app.DATA = Path(sys.argv[2]) / "epic"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
def cache(user, text, at):
    f = D / "acc" / user / "library-cache.json"; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text, "utf-8"); os.utime(f, (at, at))
lib = lambda *rows: json.dumps({"items": [{"title": t, "owned": o} for t, o in rows], "schemaVersion": 4})
assert library.epic_library(D / "acc") is None
cache("eski", lib(("Eski Hesap", True)), 1000); cache("yeni", lib(("Watch Dogs", True), ("Alfa™", True), ("İade", False), (None, True), ("Alfa™", True)), 2000)
names = lambda: [r["title"] for r in library.epic_library(D / "acc")]
assert names() == ["Alfa™", "Watch Dogs"]
# kapak, ek paket ve süre ayrı dosyalardan; bozuk olsalar da oyunlar gelir
row = lambda t, n: {"title": t, "owned": True, "appId": {"itemId": "i" + n, "appName": "a" + n}}
cache("yeni", json.dumps({"items": [row("Oyun", "1"), row("Paket", "2")]}), 2000)
art = [{"type": "DieselGameBox", "url": "https://cdn1.epicgames.com/a b (1).jpg", "width": 2560}, {"type": "DieselGameBoxTall", "url": "https://t", "width": 9999}]
item = lambda main: {"item": {"mainGameItem": main, "categories": [{"path": "games"}], "keyImages": art}}
(D / "acc/yeni/playtime-cache.json").write_text(json.dumps({"items": [{"artifactId": "a1", "totalTime": 7250}]}), "utf-8")
(D / "catalog-cache.json").write_text(json.dumps({"items": {"i1": item(None), "i2": item({"id": "i1"})}}), "utf-8")
r = library.epic_library(D / "acc"); assert [(x["title"], x["dlc"], x["mins"]) for x in r] == [("Oyun", False, 120), ("Paket", True, 0)] and r[0]["img"] == "https://cdn1.epicgames.com/a%20b%20%281%29.jpg?w=640&resize=1", r
for bad in ("", "[]", '{"items": []}', '{"items": {"i1": 5}}'): (D / "catalog-cache.json").write_text(bad); (D / "acc/yeni/playtime-cache.json").write_text(bad); assert names() == ["Oyun", "Paket"], bad
for bad in ("", "{", "[]", "{}", '{"items": 5}', '{"items": [1]}', "null"): cache("yeni", bad, 2000); assert library.epic_library(D / "acc") is None, bad
sources.steam_assets = lambda ids: {}; O = sources.offer
s = app.STORE = app.Store(); app.ARGS.port = 8796
s.offers["GOG"] = [O("Alfa", "GOG", 5., 10., "https://a/"), O("Alfa 2", "GOG", 5., 10., "https://b/"), O("Watch_Dogs™", "Steam", 5., 10., "https://c/", appid=3)]; s.rebuild()
srv = app.Server(("127.0.0.1", 8796), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None):
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8796" + path, None if body is None else json.dumps(body).encode())) as r: return json.loads(r.read())
owned = lambda: {g["title"] for g in call("/api/games")["games"] if g["owned"]}
library.steam_appids = lambda: []; library.epic_titles = lambda: []
library.epic_library = lambda: None; s.scan_library(); assert call("/api/status")["epic"] is None and not owned()
library.epic_library = lambda: [{"title": "Alfa™", "img": "", "dlc": False, "mins": 30}, {"title": "Watch Dogs", "img": "https://w", "dlc": False, "mins": 0}, {"title": "Ek", "img": "", "dlc": True, "mins": 0}]; s.scan_library()
assert call("/api/status")["epic"] == {"on": True, "count": 3, "listed": 2} and owned() == {"Alfa", "Watch_Dogs™"} and call("/api/games?hideowned=1")["total"] == 1
library.epic_library = lambda: None; s.scan_library(); assert len(owned()) == 2      # dosya o an okunamazsa liste kaybolmaz
call("/api/settings", {"epic": False}); st = call("/api/status"); assert not owned() and not st["anyOwned"] and st["epic"]["count"] == 3 and st["library"] == 0 and call("/api/library") == [] and app.Store().settings["epic"] is False
# Epic'te zaten olan bedava oyun: vitrine, bildirime ve hatırlatmaya girmez; başka mağazada bedavaysa girer
call("/api/settings", {"epic": True}); toasts = []; app.toast = lambda *a: toasts.append(a); app.save("seen.json", [])
end = app.datetime.fromtimestamp(app.time.time() + 3600, app.timezone.utc).isoformat()
free = lambda t, store: O(t, store, 0., 10., "https://" + t, pct=100, end=end)
s.offers["GOG"] = [free("Alfa", "Epic Games"), free("Yeni", "Epic Games")]; s.rebuild(); s.announce(); s.remind()
assert toasts and all("Yeni" in " ".join(t) for t in toasts) and {g["title"]: g["got"] for g in call("/api/games?view=bedava")["games"]} == {"Alfa": True, "Yeni": False}, toasts
s.offers["GOG"] = [free("Alfa", "Steam")]; s.rebuild(); assert not call("/api/games?view=bedava")["games"][0]["got"]
# kütüphanem: iki mağaza birleşir, indirimdeki oyun fiyatıyla, olmayan boş teklifle gelir
s.account = {"steamid": "1", "name": "n", "avatar": "", "owned": [3, 50], "games": [{"appid": 3, "title": "Watch_Dogs™", "mins": 60}, {"appid": 50, "title": "Eski Oyun", "mins": 5}, {"appid": 51, "title": "", "mins": 0}]}
s.offers["GOG"] = [O("Alfa", "GOG", 5., 10., "https://a/"), O("Watch_Dogs™", "Steam", 5., 10., "https://c/", appid=3)]; s.rebuild()
shelf = {g["title"]: g for g in call("/api/library")}
assert {t: (g["lib"], g["mins"], len(g["offers"]), g["dlc"]) for t, g in shelf.items()} == {"Alfa™": (["Epic Games"], 30, 1, False), "Eski Oyun": (["Steam"], 5, 0, False), "Watch_Dogs™": (["Steam", "Epic Games"], 60, 1, False), "Ek": (["Epic Games"], 0, 0, True)}, shelf
assert "/50/" in shelf["Eski Oyun"]["img"] and call("/api/status")["library"] == 3 and all(g["owned"] for g in shelf.values())
s.account = {}
assert "Watch Dogs" not in json.dumps(call("/api/backup"))
print("epic TAMAM")
