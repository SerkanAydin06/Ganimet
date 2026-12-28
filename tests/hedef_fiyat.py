import json, shutil, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
D = app.DATA = Path(sys.argv[2]) / "t12"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
O = sources.offer; toasts = []; app.toast = lambda *a: toasts.append(a)
app.account.wishlist_offers = lambda ids: []; sources.steam_assets = lambda ids: {}
s = app.STORE = app.Store(); app.save("seen.json", [])
def put(price, base=20., **k): s.offers["GOG"] = [O("Alfa", "GOG", price, base, "https://a/", **k)]; s.rebuild()
put(12.); gid = s.games[0]["id"]
app.ARGS.port = 8792; srv = app.Server(("127.0.0.1", 8792), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None):
    r = urllib.request.Request("http://127.0.0.1:8792" + path, None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, None
T = lambda t: call("/api/hearts/target", [{"id": gid, "title": "Alfa", "target": t}])
c, f = T(5); assert c == 200 and f[gid]["target"] == 5; time.sleep(.3)
s.announce(); assert not toasts, "hedef üstünde bildirim olmamalı"
put(8.); s.announce(); assert not toasts
put(4.99, region="US"); s.announce(); assert len(toasts) == 1 and "Hedef" in toasts[0][0] and "ABD" in toasts[0][1], toasts
s.announce(); assert len(toasts) == 1
put(3.); s.announce(); assert len(toasts) == 2
f = call("/api/hearts/add", [{"id": gid, "title": "Alfa"}])[1]; assert f[gid]["target"] == 5, "yeniden kalplemek hedefi silmemeli"
T(10); time.sleep(.3); s.announce(); assert len(toasts) == 2, "zaten altındayken bildirim gitmemeli"
c, f = T(None); assert c == 200 and "target" not in f[gid]; time.sleep(.3); s.announce(); assert len(toasts) == 2
put(2., 20.); s.announce(); assert len(toasts) == 3 and "%90" in toasts[2][1]
for bad in (0, -1, 5000, "5", True, float("nan"), float("inf")): assert T(bad)[0] == 400, bad
assert call("/api/hearts/target", [])[0] == 400 and call("/api/hearts/target", {"a": 1})[0] == 400
n = []; real = sources.price_low
sources.price_low = lambda t, a: (n.append(1), {"price": 1.5, "date": 1})[1]
assert call("/api/low?title=Alfa")[1]["low"]["price"] == 1.5 and call("/api/low?title=Alfa")[0] == 200 and len(n) == 1
def limit(t, a): n.append(1); raise urllib.error.HTTPError("u", 429, "x", {}, None)
sources.price_low = limit; assert call("/api/low?title=Beta")[0] == 500 and call("/api/low?title=Beta")[0] == 500 and len(n) == 2
print("TAMAM", toasts)
