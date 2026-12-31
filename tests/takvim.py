import json, shutil, sys, threading, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, sources
D = app.DATA = Path(sys.argv[2]) / "t16"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
O = sources.offer; T = []; app.toast = lambda *a: T.append(a); sources.steam_assets = lambda ids: {}; app.account.wishlist_offers = lambda ids: []
s = app.STORE = app.Store()
utc = lambda h: (datetime.now(timezone.utc) + timedelta(hours=h)).isoformat()
F = lambda t, h=None, store="Epic Games", exact=True, base=10., **k: O(t, store, 0., base, "https://a/", pct=100, end=utc(h) if h else None, endExact=exact, **k)
def put(*o): s.offers["GOG"] = list(o); s.rebuild()
app.ARGS.port = 8793; srv = app.Server(("127.0.0.1", 8793), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body=None, **h):
    r = urllib.request.Request("http://127.0.0.1:8793" + path, None if body is None else json.dumps(body).encode(), h)
    try:
        with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, None
titles = lambda v: {g["title"] for g in call("/api/games?view=" + v)[1]["games"]}
s.settings["small"] = True
put(F("Yakin", 2), F("Uzak", 30), F("Ufak", 2, "itch.io"), F("Tarihsiz"), F("Gelecek", 60, start=utc(20)), O("Ucuz", "Steam", 5., 10., "https://u/"))
assert titles("takvim") == {"Yakin", "Uzak", "Ufak", "Tarihsiz", "Gelecek"}, titles("takvim")
s.remind(); assert not T, "ilk taramadan once hatirlatma yok"
app.save("seen.json", []); s.remind(); assert T == [("Kaçırma: Yakin", "Epic Games üzerinde bedava, 2 saat kaldı.")], T
s.remind(); assert len(T) == 1
ids = {g["title"]: g["id"] for g in s.games}; I = lambda t: [{"id": ids[t], "title": t}]
# ayarlar
assert call("/api/settings")[1] == {"small": True, "free": True, "wish": True, "remind": 3, "epic": True, "inapp": True, "autostart": None}
for bad in ({"remind": 5}, {"remind": True}, {"free": 1}, {"x": True}, [1], "a", None and 0): assert call("/api/settings", bad)[0] == 400 if bad is not None else True, bad
assert call("/api/settings", {"remind": 24})[1]["remind"] == 24 and app.Store().settings["remind"] == 24
assert call("/api/settings", {"free": True}, Origin="https://evil.example")[0] == 403
# aldim
c, r = call("/api/claims/add", I("Uzak") + I("Ucuz") + [{"id": "0" * 12, "title": "yok"}]); assert c == 200 and list(r) == [ids["Uzak"]] and r[ids["Uzak"]]["worth"] == 10
at = r[ids["Uzak"]]["at"]; time.sleep(1.1); assert call("/api/claims/add", I("Uzak"))[1][ids["Uzak"]]["at"] == at
for v in ("bedava", "takvim", "hepsi"): assert "Uzak" not in titles(v)
st = call("/api/status")[1]; assert st["claims"] == 1 and st["anyOwned"] and st["free"] == 3, st
put(F("Uzak", 20)); s.remind(); s.announce(); assert len(T) == 1, "alinana bildirim gitmemeli"
put(O("Uzak", "Steam", 5., 10., "https://u/")); g = call("/api/games")[1]["games"][0]; assert g["title"] == "Uzak" and g["owned"], "ucretliye donunce kutuphanende gorunur"
assert app.Store().claims == s.claims and call("/api/claims/remove", I("Uzak"))[1] == {}
# saati bilinmeyen: yalniz son gun, 10'dan sonra
real = app.datetime
class Fake(real):
    h = 9
    @classmethod
    def now(cls, tz=None): return real.now(tz) if tz else real.now().replace(hour=cls.h)
app.datetime = Fake; today = f"{real.now():%Y-%m-%d}T23:59:00"
put(O("Belirsiz", "GOG", 0., 5., "https://b/", pct=100, end=today)); s.remind(); assert len(T) == 1
Fake.h = 11; s.remind(); assert len(T) == 2 and "bugün son gün" in T[1][1]; app.datetime = real
put(*[F(f"Cok{i}", 1) for i in range(5)]); s.remind(); assert len(T) == 3 and T[2][0].startswith("5 bedava oyunun")
# kapaliyken susar ve birikmez
call("/api/settings", {"free": False, "remind": 0}); put(F("Sessiz", 1)); s.announce(); s.remind(); assert len(T) == 3
call("/api/settings", {"free": True}); s.announce(); assert len(T) == 3
put(F("Sesli", 90)); s.announce(); assert len(T) == 4
print("TAMAM", T)
