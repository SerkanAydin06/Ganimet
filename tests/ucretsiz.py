"""Her zaman ücretsiz oyunlar: seçme kuralı, kendi sayfası; Bedava, Tüm fırsatlar ve bildirimler etkilenmez."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
app.DATA = Path(sys.argv[2]) / "ucretsiz"; app.DATA.mkdir(); T = []; app.toast = lambda *a: T.append(a)
O = sources.offer; sources.time.sleep = lambda n: None
def st(i, title, reviews, rating, price=0., pct=0): o = O(title, "Steam", price, 10. if pct else price, f"https://s/{i}", appid=i, reviews=reviews, rating=rating); o["pct"] = pct; return o
rows = [st(1, "Dev", 900000, 85), st(2, "Tartismali", 30000, 40), st(3, "Sevilen", 600, 90), st(4, "Kotu", 5000, 50), st(5, "Bilinmeyen", 10, 100), st(6, "Paketli", 9000, 90, 14.99), st(7, "Kampanya", 9000, 90, 0., 100), st(8, "Indirimde", 9000, 90, 2., 80), st(1, "Dev", 900000, 85)]
sources._steam_search = lambda q, retries=2: {"results_html": q["start"]}; sources._steam_rows = lambda start, games_only=True: [dict(o) for o in rows] if start in (0, 100) else []
gog = lambda t, n, r: {"title": t, "price": {"finalMoney": {"amount": "0"}, "baseMoney": {"amount": "0"}}, "storeLink": "https://g/", "reviewsRating": r, "reviewsCount": n}
sources.fetch = lambda url, retries=2: {"products": [gog("Klasik", 90, 45), gog("Klasik Demo", 90, 45), gog("Az Yorumlu", 3, 50)]}
f2p = sources.free_to_play(); epic = {t for t, *_ in sources.EPIC_F2P}
assert sorted(o["title"] for o in f2p if o["store"] != "Epic Games") == ["Dev", "Klasik", "Paketli", "Sevilen", "Tartismali"] and epic == {o["title"] for o in f2p if o["store"] == "Epic Games"}
assert all(o["pct"] == o["price"] == o["base"] == 0 and o["f2p"] for o in f2p)
def down(*a, **k): raise OSError
sources.fetch = down; assert len(sources.free_to_play()) == len(f2p) - 1, "GOG yanıt vermezse Steam ve Epic yine gelir"
s = app.STORE = app.Store(); s.offers = {app.F2P: f2p, "GOG": [O("Dev", "Fanatical", 5., 10., "https://f/"), O("Indirimli", "GOG", 5., 10., "https://i/"), O("Bedava", "GOG", 0., 10., "https://b/"), O("Cikmamis", "Steam", 0., 0., "https://c/") | {"pct": 0}]}
s.rebuild(); names = lambda **p: [g["title"] for g in app.query(s.games, p, s.me())["games"]]
got = names(view="ucretsiz"); assert set(got) == {"Dev", "Klasik", "Paketli", "Sevilen", "Tartismali"} | epic and got[0] == "Dev" and set(got[1:8]) == epic, got
assert names(view="bedava") == ["Bedava"] and sorted(names()) == ["Bedava", "Dev", "Indirimli"]
r = app.query(s.games, {"view": "ucretsiz"}); assert r["stores"] == {"Steam": 4, "GOG": 1, "Epic Games": 7}
assert names(view="ucretsiz", stores="Epic Games", genre="Spor") == ["Rocket League"]
d = app.Handler.status(None); assert d["f2p"] == 12 and d["free"] == 1 and d["total"] == 3
app.save("seen.json", []); s.announce(); assert [t for t, _ in T] == ["Bedava: Bedava"], T
assert app.F2P in app.QUEUES[0][0], "Steam sınırına takılmamak için sırada beklemeli"
print("ucretsiz TAMAM")
