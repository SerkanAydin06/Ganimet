import json, shutil, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, library, sources
D = app.DATA = Path(sys.argv[2]) / "t10"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
# kurulu oyunlar (örnek dosyalar)
m = D / "man"; m.mkdir()
(m / "a.item").write_text(json.dumps({"DisplayName": "Örnek: Oyun™", "AppName": "A", "MainGameAppName": "A", "bIsApplication": True}), "utf-8")
(m / "b.item").write_text(json.dumps({"DisplayName": "Ek Paket", "AppName": "B", "MainGameAppName": "A"}), "utf-8")
(m / "c.item").write_text("bozuk")
assert library.epic_titles(m) == ["Örnek: Oyun™"]; assert library.epic_titles(D / "yok") == []
(D / "steamapps").mkdir(); (D / "steamapps/libraryfolders.vdf").write_text('"libraryfolders"\n{\n"0"\n{\n"path" "C:\\\\S"\n"totalsize" "0"\n"apps"\n{\n"10"\t\t"123"\n"620"\t\t"456"\n}\n}\n}')
assert library.steam_appids(D) == [10, 620]
O = sources.offer; toasts = []; app.toast = lambda *a: toasts.append(a)
fake = []; app.account.wishlist_offers = lambda ids: [o for o in fake if o["appid"] in ids]; sources.steam_assets = lambda ids: {}
s = app.STORE = app.Store()
def put(*o): s.offers["GOG"] = list(o); s.rebuild()
put(O("Alfa", "GOG", 5., 10., "https://a/"), O("Beta", "Steam", 9., 10., "https://b/", appid=7), O("Örnek Oyun", "Epic Games", 1., 2., "https://c/"))
app.save("seen.json", [])
ids = {g["title"]: g["id"] for g in s.games}
app.ARGS.port = 8791; srv = app.Server(("127.0.0.1", 8791), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None, **h):
    r = urllib.request.Request("http://127.0.0.1:8791" + path, None if body is None else json.dumps(body).encode(), h)
    try:
        with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, None
fake.append(O("Gama", "Steam", 20., 20., "https://g/", appid=99))
gid = app.group_offers([fake[0]], {})[0]["id"]
c, f = call("/api/hearts/add", [{"id": ids["Alfa"], "title": "Alfa"}, {"id": ids["Beta"], "title": "Beta"}, {"id": gid, "title": "Gama", "appid": 99}])
assert c == 200 and f[ids["Beta"]]["appid"] == 7; time.sleep(.5)
s.announce(); assert not toasts, toasts          # zaten indirimdeyken eklenene bildirim yok
r = call("/api/games?view=istek")[1]; assert [g["title"] for g in r["games"]][-1] == "Gama" and r["total"] == 3
assert call("/api/status")[1]["wish"] == 3
fake[0] = O("Gama", "Steam", 5., 20., "https://g/", appid=99); s.run_source(app.HEARTS); s.announce(); assert len(toasts) == 1 and "Gama" in toasts[0][0], toasts
put(O("Alfa", "Epic Games", 0., 10., "https://a/", pct=100)); s.announce(); assert len(toasts) == 2 and "bedava" in toasts[1][1], toasts
s.announce(); assert len(toasts) == 2
put(O("Yepyeni", "Steam", 0., 10., "https://y/", pct=100)); s.announce(); assert toasts[-1][0] == "Bedava: Yepyeni" and len(toasts) == 3
s.installed = library.steam_appids(D), library.epic_titles(m); put(O("Örnek Oyun", "Epic Games", 1., 2., "https://c/"), O("X", "Steam", 1., 2., "https://x/", appid=620))
assert {g["title"] for g in call("/api/games")[1]["games"] if g["owned"]} == {"Örnek Oyun", "X"} and call("/api/games?hideowned=1")[1]["total"] == 1
c, f = call("/api/hearts/remove", [{"id": "000000000000", "title": "", "appid": 99}]); assert gid not in f and len(f) == 2
assert app.Store().favs == f
for bad in ({"a": 1}, [1], "x", [{"id": "../x", "title": "t"}]): c, _ = call("/api/hearts/add", bad); assert c in (200, 400)
assert len(s.favs) == 2 and call("/api/hearts/add", [], Origin="https://evil.example")[0] == 403
print("TAMAM", toasts)
