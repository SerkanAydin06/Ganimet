"""Telefon sürümü: dosyalar eksiksiz, kişisel veri yok, alt klasörde açılıyor, görüntüler ayıklanıyor."""
import json, re, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, mobil, sources
app.DATA = Path(sys.argv[2]) / "mobil"; app.DATA.mkdir(); app.toast = lambda *a: None
O = sources.offer; S = mobil.PREFIX[0]
s = app.Store(); s.rate = 40.; s.account = {"steamid": "7", "name": "gizli", "wishlist": [9]}
s.offers = {"Steam 1": [O("Oyun", "Steam", 5., 10., "https://store.steampowered.com/app/5/", appid=5, img=S + "5/a.jpg?t=1", genres=["Korku"], tr=0)],
            "Epic bedava": [O("Hediye", "Epic Games", 0., 20., "https://store.epicgames.com/tr/p/h", img="https://cdn1.epicgames.com/x.jpg", hero="https://cdn1.epicgames.com/b.jpg", desc="Tanıtım", start="2020-01-01T00:00:00Z", end="2999-01-01T00:00:00Z", endExact=True)],
            app.WISHLIST: [O("Gizli oyun", "Steam", 1., 2., "https://g/", appid=9)]}
s.assets = {"5": {"img": S + "5/k.jpg?t=2", "img2": S + "5/k_2x.jpg?t=2", "tr": 1}}
s.offers = {k: v for k, v in s.offers.items() if k not in mobil.PERSONAL}; s.rebuild()
# görüntüler: cinsel içerikli olanda yalnızca tanıtım
item = lambda i, ids: {"id": i, "content_descriptorids": ids, "basic_info": {"short_description": f"T{i}"}, "screenshots": {"all_ages_screenshots": [{"filename": f"steam/apps/{i}/ss_{n}.jpg?t=1"} for n in range(20)]},
                       "trailers": {"highlights": [{"trailer_url_format": "steam/apps/${FILENAME}?t=3", "screenshot_medium": "8/m.jpg", "all_ages": True, "adaptive_trailers": [{"encoding": "dash_h264", "cdn_path": "d"}, {"encoding": "hls_h264", "cdn_path": "5/h.m3u8"}]}]}}
sources.fetch = lambda url, retries=2: {"response": {"store_items": [item(5, [2]), item(6, [3])]}}
seen = mobil.media([5, 6, 7])
assert seen["5"][:4] == ["T5", [f"5/ss_{n}.jpg?t=1" for n in range(8)], "5/h.m3u8", "8/m.jpg?t=3"] and seen["6"][:4] == ["T6", [], "", ""] and seen["7"][:4] == ["", [], "", ""]
out = Path(sys.argv[2]) / "sayfa"; mobil.write(out, s.games, s.rate, 123, seen)
state = json.loads((out / "durum.json").read_text("utf-8")); raw = (out / state["veri"]).read_text("utf-8"); d = json.loads(raw)
assert state["at"] == d["at"] == 123 and d["rate"] == 40 and len(d["games"]) == 2 and "izli" not in raw
full = lambda u: d["pre"][int(u[0])] + u[2:] if u[1] == "|" else u
steam, epic = sorted(d["games"], key=lambda g: g[1] != "Oyun")
assert steam[2:4] == [0, 5] and full(steam[4]) == S + "5/k.jpg?t=2" and steam[5] == 1 and steam[10] == 1 and [d["genres"][i] for i in steam[9]] == ["Korku"]
assert d["shops"][steam[11][0][0]] == "Steam" and steam[11][0][1:4] == [5., 10., 50] and full(steam[11][0][4]).endswith("/app/5/") and len(steam[11][0]) == 6
assert epic[11][0][6:] == ["2020-01-01T00:00:00Z", "2999-01-01T00:00:00Z", 1] and full(epic[12]["hero"]) == "https://cdn1.epicgames.com/b.jpg" and epic[12]["desc"] == "Tanıtım"
assert len(list((out / "d").iterdir())) == 256 and json.loads((out / "d" / f"{steam[0][:2]}.json").read_text("utf-8"))[steam[0]][0] == "T5"
# sayfa /Ganimet/ altında durduğu için kökten başlayan adres kalmamalı; çevrimdışı listesi gerçek dosyalar olmalı
page, css, sw = ((out / n).read_text("utf-8") for n in ("index.html", "style.css", "sw.js"))
assert not re.search(r'(src|href)="/', page) and "url(/" not in css and "/*KABUK*/" not in sw and 'class="mobil"' in page
need = {*re.findall(r'(?:src|href)="\./([\w.-]+)"', page), *re.findall(r"url\(\./([\w.-]+)\)", css), *json.loads(re.search(r"DOSYALAR = (\[.*?\]);", sw)[1])} - {"./"}
assert need and all((out / n).is_file() for n in need), need
for i in json.loads((out / "manifest.webmanifest").read_text("utf-8"))["icons"]: assert (out / i["src"]).is_file()
# iki tarafın kuralları birlikte değişsin
js = (out / "veri.js").read_text("utf-8")
assert set(re.search(r"MAJOR = new Set\((\[.*?\])\)", js)[1].strip("[]").replace('"', "").split(", ")) == app.MAJOR and all(f"{k}:" in js for k in app.SORTS)
print("mobil TAMAM")
