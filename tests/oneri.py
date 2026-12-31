"""Ne oynasam?: kütüphanedeki oyunun türü, puanı ve başlatma bilgisi; başlatma adresleri."""
import json, sys, threading, time, urllib.error, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, library, opener, sources
D = app.DATA = Path(sys.argv[2]) / "oneri"; D.mkdir()
# launcher kaydı: üç parça da sağlamsa oyun başlatılabilir
def epic(app_id):
    f = D / "acc/u/library-cache.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"items": [{"title": "Alfa", "appId": app_id}]}), "utf-8"); return library.epic_library(D / "acc")[0].get("play")
good = {"namespaceId": "ns1", "itemId": "it2", "appName": "Ov.en-3"}
assert epic(good) == "ns1:it2:Ov.en-3"
for bad in ({}, good | {"appName": 'a" & calc'}, good | {"itemId": None}, good | {"appName": "a\n"}): assert epic(bad) is None, bad
# başlatma: kuruluysa oyun, değilse kurulum; bozuk kod uygulamaya verilmez
ran, have = [], {"steam", "com.epicgames.launcher"}; opener.os.startfile = ran.append; opener.installed = lambda s: s in have
for a in (("Steam", "620", True), ("Steam", "620", False), ("Epic Games", "ns1:it2:Ov", True), ("Epic Games", "ns1:it2:Ov", False)): assert opener.play(*a)
E = "com.epicgames.launcher://apps/ns1%3Ait2%3AOv?action="
assert ran == ["steam://rungameid/620", "steam://install/620", E + "launch&silent=true", E + "install"], ran
for a in (("Steam", "6 2", True), ("Steam", "1\n", True), ("Epic Games", "a:b", True), ("Epic Games", "a:b:c&d", True), ("GOG", "1", True)): assert not opener.play(*a), a
have.clear(); assert not opener.play("Steam", "620", True) and len(ran) == 4
# tür ve puan mağazadan gelir; kütüphanedeki eski kayıt bir kez yenilenir
asked = []
def steam(url, retries=2):
    ids = [i["appid"] for i in json.loads(urllib.parse.unquote(url.split("input_json=")[1]))["ids"]]; asked.extend(ids)
    return {"response": {"store_items": [{"id": i, "type": 6 if i == 9 else 0, "tags": [{"tagid": t} for t in (1774, 1663, 5, 19)], "reviews": {"summary_filtered": {"percent_positive": 91, "review_count": 40}},
        "assets": {"asset_url_format": "a/${FILENAME}", "main_capsule": "m.jpg"}} for i in ids if i != 8]}}
sources.fetch = steam; s = app.STORE = app.Store(); fresh = {"img": "e", "img2": "", "hero": "", "hero2": "", "tr": 1, "at": int(time.time())}
s.assets = {str(i): dict(fresh) for i in (3, 8, 9, 20)}
s.account = {"steamid": "1", "name": "n", "avatar": "", "owned": [3, 8, 9], "games": [{"appid": 3, "title": "Alfa", "mins": 60}, {"appid": 8, "title": "Kalkmis", "mins": 0}, {"appid": 9, "title": "Program", "mins": 0}]}
s.offers["GOG"] = [sources.offer("Baska", "Steam", 5., 10., "https://b/", appid=20)]; s.rebuild(); s.fetch_assets()
assert sorted(asked) == [3, 8, 9], asked
s.fetch_assets(); assert len(asked) == 3, "aynı kayıt yeniden sorulmamalı"
s.epic = [{"title": "Alfa", "img": "", "dlc": False, "mins": 0, "play": "ns1:it2:Ov"}, {"title": "Beta", "img": "", "dlc": False, "mins": 0}]; s.installed = [3], ["Beta"]
g = {x["title"]: x for x in s.shelf()}
assert g["Alfa"]["genres"] == ["Nişancı", "Aksiyon"] and (g["Alfa"]["rating"], g["Alfa"]["reviews"], g["Alfa"]["tool"]) == (91, 40, False) and g["Program"]["tool"]
assert g["Alfa"]["play"] == {"Steam": {"code": "3", "ready": True}, "Epic Games": {"code": "ns1:it2:Ov", "ready": False}} and g["Beta"]["play"] == {} and g["Kalkmis"]["genres"] == []
# sayfa yalnızca oyunu ve mağazayı söyler
app.ARGS.port = 8795; srv = app.Server(("127.0.0.1", 8795), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(body, **h):
    try:
        with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8795/api/play", body.encode(), h)) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, None
ask = json.dumps({"id": g["Alfa"]["id"], "store": "Steam"}); assert call(ask)[0] == 404
got = []; app.HOOKS["play"] = lambda *a: got.append(a) or True
assert call(ask) == (200, {"ok": True}) and got == [("Steam", "3", True)]
for bad in ("", "[]", "{}", "5", '{"id": "x", "store": "Steam"}', json.dumps({"id": g["Beta"]["id"], "store": "Steam"}), json.dumps({"id": g["Alfa"]["id"], "store": []})): assert call(bad)[0] == 400, bad
assert call(ask, Origin="https://evil.example")[0] == 403 and len(got) == 1
print("oneri TAMAM")
