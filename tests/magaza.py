"""Mağaza sayıları ve filtreler: yazan sayı kadar oyun gelir, karttaki fiyat seçilen mağazanındır, her teklif sayfanın koşuluna uyar."""
import sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
app.DATA = Path(sys.argv[2]) / "magaza"; app.DATA.mkdir()
O, T = sources.offer, []; app.toast = lambda *a: T.append(a)
later = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
s = app.STORE = app.Store()
s.offers = {"GOG": [
    O("Yengec", "Epic Games", 0., 30., "https://e/"), O("Yengec", "Steam", 15., 30., "https://s/"), O("Yengec", "GOG", 0., 30., "https://g/", start=later),
    O("Soygun", "Epic Games", 0., 0., "https://e/"), O("Soygun", "Steam", 30., 30., "https://s/"),
    O("Iki", "Steam", 0., 9., "https://s/"), O("Iki", "GOG", 0., 9., "https://g/"),
    O("Kule", "Fanatical", 4., 20., "https://f/"), O("Kule", "Steam", 16., 20., "https://s/"), O("Kule", "GOG", 20., 20., "https://g/"),
    O("Ileride", "Epic Games", 0., 20., "https://e/", start=later), O("Ileride", "Steam", 10., 20., "https://s/"),
    O("Kalp", "Steam", 20., 20., "https://s/"), O("Kalp", "Epic Games", 18., 20., "https://e/")]}
s.rebuild(); me = s.me()
ask = lambda **p: app.query(s.games, p, me)
names = lambda r: sorted(g["title"] for g in r["games"])
# kullanıcının gördüğü hata: Epic'te bedava, Steam'de paralı oyun Steam'in bedavası sayılıyordu
r = ask(view="bedava"); assert r["stores"] == {"Epic Games": 2, "Steam": 1, "GOG": 1} and r["total"] == 3, r["stores"]
assert names(ask(view="bedava", stores="Steam")) == ["Iki"] and names(ask(view="bedava", stores="Steam|GOG")) == ["Iki"]
# indirimsiz mağaza sayılmaz; seçilen mağazanın fiyatı gösterilir
assert names(ask(stores="GOG")) == ["Iki"]
g = next(g for g in ask(stores="Steam")["games"] if g["title"] == "Kule"); assert (g["price"], g["pct"], g["offers"][0]["store"], len(g["offers"])) == (16., 20, "Steam", 3)
g = next(g for g in ask(stores="Steam")["games"] if g["title"] == "Yengec"); assert g["price"] == 15 and not g["free"]
assert ask(stores="Steam", sort="ucuz")["games"][1]["title"] == "Ileride"
assert names(ask(stores="Steam", pct="75")) == ["Iki"] and "Kule" in names(ask(pct="75")) and names(ask(stores="Steam", max="5")) == ["Iki"]
assert next(g for g in s.games if g["title"] == "Kule")["price"] == 4, "asıl kayıt değişmemeli"
# her sayfada ve filtrede: düğmedeki sayı = o mağaza seçilince gelen oyun
me.favs = {next(g["id"] for g in s.games if g["title"] == "Kalp"): {"title": "Kalp"}}
for view in ("hepsi", "bedava", "takvim", "yakinda", "istek"):
    for f in ({}, {"pct": "50"}, {"max": "15"}, {"q": "k"}):
        for store, n in ask(view=view, **f)["stores"].items():
            r = ask(view=view, stores=store, **f)
            assert r["total"] == n == len(r["games"]) and all(g["offers"][0]["store"] == store for g in r["games"]), (view, f, store, n, r["total"])
assert ask(view="istek", stores="Steam")["total"] == 1
g = ask(view="yakinda", stores="GOG")["games"][0]; assert g["title"] == "Yengec" and g["soon"]
app.UPDATE.update(ready=None); st = app.Handler.status(None); assert st["free"] == 3 == ask(view="bedava")["total"] and st["total"] == ask()["total"], st
# bildirim: henüz başlamamış bedava "şimdi" diye yazılmaz, başlayınca ayrıca haber verilir
app.save("seen.json", []); s.announce(); seen = app.load("seen.json", {})
y = next(g["id"] for g in s.games if g["title"] == "Yengec"); assert f"{y}:Epic Games" in seen and f"{y}:GOG" not in seen
assert ("Bedava: Yengec", "Epic Games üzerinden hesabına ekleyebilirsin.") in T, T
# Steam satırı: 0 bildirilen fiyat kutudan okunur; paket indirimi oyunun sanılmaz
row = lambda i, out, inn, bundle, pct, orig: f'''<a href="x" data-ds-itemkey="App_{i}"><span class="title">Oyun {i}</span><div class="search_price_discount_combined" data-price-final="{out}">
<div class="discount_block search_discount_block" data-price-final="{inn}" data-bundlediscount="{bundle}" data-discount="{pct}"><div class="discount_original_price">${orig}</div></div></div></a>'''
page = row(1, 0, 2499, 0, 50, 49.99) + row(2, 419, 337, 40, 78, 15.28) + row(3, 359, 250, 60, 92, 31.26) + row(4, 0, 0, 0, 100, 9.99) + row(5, 900, 720, 20, 20, 18.00)
def fake(url, retries=2):
    if "appdetails" in url: calls.append(url); return {"2": {"data": {"price_overview": {"currency": "USD", "initial": 1049, "final": 419, "discount_percent": 60}}}, "3": {"data": []}}
    return {"results_html": page if "start=0&" in url else ""}
calls = []; sources.fetch = fake; sources.time.sleep = lambda n: None
got = {o["appid"]: (o["price"], o["base"], o["pct"]) for o in sources.steam_deals(0)}
assert got[1] == (24.99, 49.99, 50) and got[2] == (4.19, 10.49, 60) and got[3] == (3.59, 17.95, 80) and got[4] == (0, 9.99, 100) and 5 not in got, got
assert len(calls) == 1
# küçük mağazaların bedavası: yalnızca Steam'de çok beğenilen görünür, ayarla hepsi gelir; indirimleri ve istek listesi etkilenmez
s.offers = {"GOG": [O("Amator", "itch.io", 0., 3., "https://i/"), O("Sevilen", "Stove", 0., 25., "https://v/", rating=95, reviews=1386), O("Az yorumlu", "IndieGala", 0., 2., "https://i/", rating=100, reviews=11),
    O("Epicten", "Epic Games", 0., 5., "https://e/"), O("Indirimli", "IndieGala", 5., 20., "https://i/"), O("Karma", "itch.io", 0., 20., "https://i/"), O("Karma", "Steam", 10., 20., "https://s/"),
    O("Hediye", "Diğer", 0., 0., "https://d/", kind="dlc")]}
s.rebuild(); me = s.me()
assert names(ask(view="bedava")) == names(ask(view="takvim")) == ["Epicten", "Sevilen"] and app.Handler.status(None)["free"] == 2
assert names(ask()) == ["Epicten", "Indirimli", "Karma", "Sevilen"] and next(g for g in ask()["games"] if g["title"] == "Karma")["price"] == 10
assert "Hediye" in names(ask(view="bedava", dlc="1"))
s.set_settings({"small": True}); me = s.me(); assert len(ask(view="bedava")["games"]) == 5 == app.Handler.status(None)["free"]
s.set_settings({"small": False}); s.favs = {next(g["id"] for g in s.games if g["title"] == "Amator"): {"title": "Amator"}}; me = s.me()
assert names(ask(view="istek")) == ["Amator"] and app.valid_setting("small", True) and not app.valid_setting("small", 1)
print("magaza TAMAM")
