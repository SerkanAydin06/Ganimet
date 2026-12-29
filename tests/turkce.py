import json, sys, time, urllib.parse
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources, update
D = app.DATA = Path(sys.argv[2]) / "turkce"; D.mkdir()
langs = {1: [{"elanguage": 0}, {"elanguage": 21, "supported": True}], 2: [{"elanguage": 21, "full_audio": True}], 3: [{"elanguage": 0}], 4: None}
asked = []
def steam(url, retries=2):
    q = json.loads(urllib.parse.unquote(url.split("input_json=")[1])); assert q["data_request"]["include_supported_languages"]
    ids = [i["appid"] for i in q["ids"]]; asked.extend(ids)
    return {"response": {"store_items": [{"id": i, "appid": i, "assets": {"asset_url_format": "x/${FILENAME}", "header": "h"}, "supported_languages": langs[i]} for i in ids]}}
sources.fetch = steam; s = app.STORE = app.Store()
O = lambda t, i=None, **k: sources.offer(t, "GOG" if "tr" in k else "Steam", 5., 10., "https://a/", appid=i, **k)
old = O("Eski", 1); del old["tr"]       # onceki surumun kaydi
s.assets = {"1": {"img": "i", "hero": "h"}}
s.offers["GOG"] = [old, O("Ses", 2), O("Yok", 3), O("Belirsiz", 4), O("Bilinmez"), O("Gog", tr=1), O("Yok", tr=1), O("GogYok", tr=0)]
s.rebuild(); s.fetch_assets()
assert sorted(asked) == [1, 2, 3, 4], asked
assert {g["title"]: g["tr"] for g in s.games} == {"Eski": 1, "Ses": 2, "Yok": 1, "Belirsiz": None, "Bilinmez": None, "Gog": 1, "GogYok": 0}
names = lambda **p: {g["title"] for g in app.query(s.games, p)["games"]}
assert names(tr="1") == {"Eski", "Ses", "Yok", "Gog"} and len(names()) == 7
s.fetch_assets(); assert len(asked) == 4, "taze bilgi yeniden sorulmamali"
s.assets["1"]["at"] -= app.ASSET_KEEP; s.fetch_assets(); assert asked[4:] == [1]
# GOG'un Turkce listesi: iki sayfa okunur; okunamazsa bilinmiyor sayilir
P = lambda i: {"id": str(i), "title": f"o{i}", "storeLink": "https://g/", "price": {"finalMoney": {"amount": "1"}, "baseMoney": {"amount": "2"}}}
def gog(url, retries=2, broken=False):
    q = dict(urllib.parse.parse_qsl(url.split("?")[1])); page = int(q["page"])
    if "languages" in q:
        if broken and page == 2: raise OSError("x")
        return {"pages": 2, "products": [P(page)]}
    return {"pages": 1, "products": [P(1), P(2), P(3)]}
sources.fetch = gog; assert [o["tr"] for o in sources.gog_deals()] == [1, 1, 0]
sources.fetch = lambda u, r=2: gog(u, r, True); assert [o["tr"] for o in sources.gog_deals()] == [None] * 3
# guncelleme: once surum dosyasi; okunamaz ya da bozuksa GitHub'in kendisi
api = {"tag_name": "v9.0.0", "assets": [{"name": update.ASSET, "browser_download_url": update.DOWNLOADS + "v9.0.0/" + update.ASSET, "digest": "sha256:" + "B" * 64}]}
calls = []
def github(info):
    def f(url, retries=2):
        calls.append(url.split("/")[2])
        if "api.github" in url: return api
        if isinstance(info, Exception): raise info
        return info
    return f
want = lambda c: ("9.0.0", update.DOWNLOADS + "v9.0.0/" + update.ASSET, c * 64)
sources.fetch = github({"version": "9.0.0", "sha256": "a" * 64}); assert update.latest() == want("a") and calls == ["github.com"]
for bad in (OSError("x"), {}, [], {"version": "9.0.0", "sha256": "x"}, {"version": "../9", "sha256": "a" * 64}, {"version": None, "sha256": None}):
    sources.fetch = github(bad); assert update.latest() == want("b"), bad
sources.fetch = github({"version": app.VERSION, "sha256": "a" * 64}); assert update.fetch() is None
print("turkce ve surum dosyasi TAMAM")
