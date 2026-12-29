"""Kapaklar: büyük olan seçilir, eski kayıtlar bir kez yenilenir, paketler paket numarasıyla sorulur."""
import json, sys, time, urllib.parse
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
D = app.DATA = Path(sys.argv[2]) / "kapak"; D.mkdir()
full = {"main_capsule": "m.jpg", "main_capsule_2x": "m2.jpg", "header": "h.jpg", "library_hero": "l.jpg", "library_hero_2x": "l2.jpg"}
have = {("appid", 1): full, ("appid", 2): {"header": "h.jpg"}, ("packageid", 77): {"main_capsule": "p.jpg"}}
asked = []
def steam(url, retries=2):
    out = []
    for i in json.loads(urllib.parse.unquote(url.split("input_json=")[1]))["ids"]:
        (kind, n), = i.items(); asked.append((kind, n))
        out.append({"id": n, "item_type": int(kind == "packageid"), "assets": {"asset_url_format": f"{kind}{n}/${{FILENAME}}", **have[kind, n]}})
    return {"response": {"store_items": out}}
sources.fetch = steam; s = app.STORE = app.Store()
SUB = "https://shared.fastly.steamstatic.com/store_item_assets/steam/subs/77/capsule_231x87.jpg"
O = lambda t, i=None, **k: sources.offer(t, "Steam", 5., 10., "https://a/", appid=i, **k)
s.assets = {"1": {"img": "eski", "hero": "eski", "tr": 1, "at": int(time.time())}}      # 1.8 kaydı: taze ama küçük kapaklı
s.offers["Steam"] = [O("Tam", 1), O("Az", 2), O("Paket", 77, img=SUB), O("Yalniz", img="https://g/k.jpg")]
s.rebuild(); s.fetch_assets()
assert sorted(asked) == [("appid", 1), ("appid", 2), ("packageid", 77)], asked
g = {x["title"]: [x[k].split("/", 4)[-1] for k in ("img", "img2", "hero", "hero2")] for x in s.games}
assert g["Tam"] == ["appid1/m.jpg", "appid1/m2.jpg", "appid1/l.jpg", "appid1/l2.jpg"], g
assert g["Az"][:2] == ["appid2/h.jpg", ""] and g["Az"][3] == "", g
assert g["Paket"][0] == "packageid77/p.jpg" and g["Paket"][1] == "", g
assert [x["img"] for x in s.games if x["title"] == "Yalniz"] == ["https://g/k.jpg"]
s.fetch_assets(); assert len(asked) == 3, "yenilenen kayıt yeniden sorulmamalı"
print("kapak TAMAM")
