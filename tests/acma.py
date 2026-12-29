import json, shutil, sys, threading, urllib.request, urllib.error
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import app, opener
D = app.DATA = Path(sys.argv[2]) / "acma"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
ran, web, have = [], [], {"steam", "com.epicgames.launcher"}
opener.os.startfile = ran.append; opener.webbrowser.open = web.append; real = opener.installed; opener.installed = lambda s: s in have
def go(url, *a): ran.clear(); web.clear(); return opener.open_link(url, *a), ran[:], web[:]
S, E = "https://store.steampowered.com/", "https://store.epicgames.com/"
assert go(S + "app/620/Portal_2/?x=1") == ("Steam", ["steam://openurl/https://store.steampowered.com/app/620/"], [])
assert go(S + "sub/12") == ("Steam", ["steam://openurl/https://store.steampowered.com/sub/12/"], [])
for u in ("p/oyun-1a", "tr/p/oyun-1a", "en-US/p/oyun-1a?lang=tr"): assert go(E + u) == ("Epic Games", ["com.epicgames.launcher://store/p/oyun-1a"], []), u
for u in (E + "tr/bundles/x", S + "app/x", S + "app/1\n", "https://www.gog.com/en/game/x", "https://evil.example/" + S + "app/1", "http://store.steampowered.com/app/1", "https://store.steampowered.com.evil.example/app/1"): assert go(u) == (None, [], [u]), u
assert go(S + "app/1", False) == (None, [], [S + "app/1"])        # ayar kapalı
opener.resolve = lambda u: E + "p/hediye"; g = "https://www.gamerpower.com/open/hediye"
assert go(g) == ("Epic Games", ["com.epicgames.launcher://store/p/hediye"], [])
opener.resolve = lambda u: "https://baska.example/"; assert go(g) == (None, [], [g])
have.clear(); assert go(S + "app/1") == (None, [], [S + "app/1"])  # uygulama kurulu değil
have.add("steam")
def broken(u): raise OSError
opener.os.startfile = broken; assert go(S + "app/1") == (None, [], [S + "app/1"]); assert real("ganimet-olmayan-uygulama") is False
app.STORE = app.Store(); app.ARGS.port = 8797; srv = app.Server(("127.0.0.1", 8797), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(path, body, **h):
    try:
        with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8797" + path, body.encode(), h)) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, None
assert call("/api/open", S + "app/1")[0] == 404; got = []; app.HOOKS["open"] = lambda u, a: got.append((u, a)) or "Steam"
assert call("/api/open", S + "app/1") == (200, {"app": "Steam"}) and got == [(S + "app/1", True)]
call("/api/settings", '{"inapp": false}'); call("/api/open", S + "app/2"); assert got[-1][1] is False
for bad in ("", "steam://run/1", "file:///C:/x", 'https://a/" b', "https://a/\nb", "C:\\x"): assert call("/api/open", bad)[0] == 400, bad
assert call("/api/open", S + "app/1", Origin="https://evil.example")[0] == 403 and len(got) == 2
print("acma TAMAM")
