"""1.13 incelemesinde bulunan hatalar: arama, bedava kaynağın mağaza ve tür ayrımı, yeniden deneme, güncelleme başlatılamaması."""
import io, json, sys, threading, time, types, urllib.error, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, desktop, sources
D = app.DATA = Path(sys.argv[2]) / "inceleme"; D.mkdir()
O, T = sources.offer, []; app.toast = lambda *a: T.append(a)
s = app.STORE = app.Store()
def put(*o): s.offers = {"GOG": list(o)}; s.rebuild(); return {g["title"]: g for g in s.games}
find = lambda q, **p: [g["title"] for g in app.query(s.games, {"q": q, **p}, s.me())["games"]]
# arama: sözcükler ayrı ayrı aranır
put(O("Red Dead Redemption 2", "GOG", 5., 20., "https://a/"), O("God of War", "GOG", 5., 20., "https://b/"), O("Warframe", "GOG", 5., 20., "https://c/"))
assert find("red dead 2") == ["Red Dead Redemption 2"] and find("god war") == ["God of War"] and find("reddead") == ["Red Dead Redemption 2"]
put(*s.offers["GOG"], O("Football Manager 2024", "GOG", 5., 20., "https://d/"), O("Spider-Man 2", "GOG", 5., 20., "https://e/"), O("Age of Empires II: Definitive", "GOG", 5., 20., "https://f/"))
assert find("age 2") == find("age of empires 2") == find("empires ii") == ["Age of Empires II: Definitive"] and find("man 2") == ["Spider-Man 2"], "sözcük ortası ve sayı başı eşleşmemeli"
s.offers["GOG"] = s.offers["GOG"][:3]; s.rebuild()
assert find("red dead 3") == [] and len(find("!!")) == 3 and len(find("")) == 3
# GamerPower: anahtar, adı bilinen küçük mağaza, deneme sürümü
row = lambda title, plats, **k: {"title": title, "platforms": plats, "type": "Game", "worth": "$5", "open_giveaway_url": "https://g/", **k}
sources.fetch = lambda url, retries=2: [
    row("Anahtar (Steam) Key Giveaway", "PC, Steam"), row("Hesap (Steam) Giveaway", "PC, Steam"), row("Stovelu (Stove) Giveaway", "PC"), row("Ek (Stove) Giveaway", "PC", type="DLC"),
    row("Deneme Playtest Steam Key Giveaway", "PC, Steam"), row("Erken (Beta) Steam Key Giveaway", "PC, Steam"), row("Gala (IndieGala) Giveaway", "PC, DRM-Free"), row("Adsiz Giveaway", "PC")]
got = {o["title"]: (o["store"], o["kind"]) for o in sources.gamerpower_free()}
assert got == {"Anahtar": ("Steam anahtarı", "game"), "Hesap": ("Steam", "game"), "Stovelu": ("Stove", "game"), "Ek": ("Diğer", "dlc"),
               "Deneme Playtest": ("Steam anahtarı", "dlc"), "Erken": ("Steam anahtarı", "dlc"), "Gala": ("IndieGala", "game"), "Adsiz": ("Diğer", "game")}, got
s.settings["small"] = True; app.save("seen.json", []); s.offers = {"GamerPower": sources.gamerpower_free()}; s.rebuild(); s.announce()
assert sorted(t for t, _ in T) == ["Bedava: Gala", "Bedava: Hesap"], T       # anahtar ve küçük mağaza bildirilmez
s.settings["small"] = False; T.clear(); app.save("seen.json", []); s.announce(); assert [t for t, _ in T] == ["Bedava: Hesap"], T     # varsayılan: IndieGala da bildirilmez
# CheapShark ek paketi oyun saymaz; oyunu ek paket yapmaz
g = put(O("Paket", "Epic Games", 5., 9., "https://c/", region="US", official=False), O("Paket", "Steam", 0., 9., "https://g/", pct=100, kind="dlc", official=False),
        O("Tek", "Epic Games", 5., 9., "https://c/", region="US", official=False))
assert g["Paket"]["kind"] == "dlc" and g["Tek"]["kind"] == "game", g
# zaten sahip olunan bedava oyun sona gider
put(O("Aaa", "Steam", 0., 90., "https://a/", pct=100, appid=1, rating=99, reviews=10**6), O("Bbb", "Steam", 0., 9., "https://b/", pct=100, appid=2))
assert find("", view="bedava") == ["Aaa", "Bbb"] == find("")
s.installed = ([1], []); assert find("", view="bedava") == ["Bbb", "Aaa"] == find(""); s.installed = ((), ())
# hata sonrası: düğme hemen dener; internet yokken bir dakika, sunucu hatasında on dakika beklenir
sources.fetch = lambda url, retries=2: {}; calls = []; fail = [urllib.error.URLError("yok")]
def bad(): calls.append(1); raise fail[0]
app.SOURCES = {"GOG": (bad, 60)}; app.QUEUES = []; sources.usd_try = lambda: 40.; s.updated = {}
s.refresh(); s.refresh(); assert len(calls) == 1
s.refresh(True); assert len(calls) == 2, "Yenile düğmesi hatalı kaynağı hemen denemeli"
s.tried["GOG"] -= 61; s.refresh(); assert len(calls) == 3
fail[0] = urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO()); s.refresh(True); s.tried["GOG"] -= 61; s.refresh(); assert len(calls) == 4
# mağazadan kalkmış oyun: bir kez sorulur, eski kapağı durur; çok eski kayıt atılır
asked = []; old = time.time() - 40 * 86400
sources.fetch = lambda url, retries=2: asked.append(url) or {"response": {"store_items": []}}
s.assets = {"1": {"img": "eski", "img2": "", "at": old}, "99": {"img": "x", "img2": "", "at": old - 40 * 86400}}
s.fetch_assets(); s.fetch_assets(); assert len(asked) == 1 and s.assets["1"]["img"] == "eski" and "2" in s.assets and "99" not in s.assets, (asked, s.assets)
# güncelleme başlatılamazsa pencere "kuruluyor" yazısında kalmaz
quits = []; me = types.SimpleNamespace(quitting=False, visible=True, quit=lambda: quits.append(1))
def boom(hidden): raise OSError("engellendi")
desktop.update.staged, desktop.update.begin = lambda: "9.9.9", boom; app.UPDATE.update(ready="9.9.9", state="installing")
desktop.Desktop.update(me); assert not quits and app.UPDATE["ready"] is None and app.UPDATE["state"] == "error"
desktop.update.begin = lambda hidden: None; desktop.Desktop.update(me); assert quits
# sunucu: hata anlaşılır döner, Steam'e ulaşılamazsa sayfa açılır, başka site içine gömülemez
srv = app.Server(("127.0.0.1", 0), app.Handler); app.ARGS.port = srv.server_port; app.ARGS.desktop = True
threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{srv.server_port}"
def no_disk(*a): raise OSError("disk dolu")
s.set_claims = no_disk; app.account.verify = no_disk
try: urllib.request.urlopen(urllib.request.Request(base + "/api/claims/add", b"[]", method="POST")); raise SystemExit("hata beklenirdi")
except urllib.error.HTTPError as e: assert e.code == 500 and "Yeniden dene" in json.load(e)["error"]
with urllib.request.urlopen(base + "/auth/steam/return?state=x") as r: assert "yeniden dene" in r.read().decode() and r.headers["X-Frame-Options"] == "DENY"
print("inceleme TAMAM")
