"""Telefon sürümünü hazırlar: mağazaları tarar, arayüzü ve fiyatları duran dosyalar olarak bir klasöre yazar.

GitHub Actions saatte bir çalıştırır (mobil.yml). Kişisel hiçbir şey yazılmaz: istek listesi ve kalpler telefonda durur.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import app
import sources

WEB, MOBILE = app.ROOT / "web", app.ROOT / "mobil"
SHARED = ("app.js", "style.css", "icon.svg", "archivo-latin.woff2", "archivo-latin-ext.woff2", "OFL.txt")
PERSONAL = (app.WISHLIST, app.HEARTS)
MEDIA_KEEP, MEDIA_BATCH = 30 * 86400, 50
SHOTS = 8
ENOUGH = 1000       # bundan az oyun varsa bir şeyler ters gitmiştir, eski sayfa dursun
# Adreslerin başı binlerce kez yinelenmesin diye kısaltılır; karşılığı data dosyasının "pre" alanında gider.
PREFIX = ("https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/", "https://images.gog-statics.com/", "https://cdn1.epicgames.com/",
          "https://store.steampowered.com/app/", "https://www.gog.com/en/game/", "https://www.cheapshark.com/redirect?dealID=")


def short(url):
    for i, p in enumerate(PREFIX):
        if url.startswith(p):
            return f"{i}|{url[len(p):]}"
    return url


def twice(img):
    return re.sub(r"(\.\w+)(\?|$)", r"_2x\1\2", img, count=1)


def pack(games, rate, at):
    """Oyun listesi, alan adları yinelenmeden. Açılımı mobil/veri.js içindeki unpack()."""
    shops, genres = {}, {}
    number = lambda table, name: table.setdefault(name, len(table))
    rows = []
    for g in games:
        desc = g["desc"] if g["desc"] != g["title"] else ""
        lead = g["free"] or g["upcoming"]       # vitrine çıkabilenlerin büyük görseli de hazır olsun
        rows.append([
            g["id"], g["title"], int(g["kind"] != "game"), g["appid"] or 0, short(g["img"]),
            (1 if g["img2"] == twice(g["img"]) else short(g["img2"])) if g["img2"] else 0,
            g["rating"] or 0, g["reviews"], g["year"] or 0, [number(genres, n) for n in g["genres"]], -1 if g["tr"] is None else g["tr"],
            [[number(shops, o["store"]), o["price"], o["base"], o["pct"], short(o["url"]), int(o["region"] == "US") + 2 * bool(o.get("f2p")),
              *([o["start"] or "", o["end"] or "", int(o["endExact"])] if o["start"] or o["end"] else [])] for o in g["offers"]],
            {k: v for k, v in (("hero", lead and g["hero"] != g["img"] and short(g["hero"])), ("hero2", lead and short(g["hero2"])), ("desc", lead and desc[:400]),
                               ("gift", g["gift"]), ("at", g["gift"] and g["at"]), ("worth", g.get("worth"))) if v},
        ])
    return {"at": at, "rate": rate, "pre": PREFIX, "shops": list(shops), "genres": list(genres), "games": rows}


def media(appids):
    """Oyun penceresindeki tanıtım, görüntüler ve fragman: appid -> [tanıtım, [görüntü...], fragman, kapağı, an]."""
    chunks = [appids[i:i + MEDIA_BATCH] for i in range(0, len(appids), MEDIA_BATCH)]

    def one(ids):
        q = {"ids": [{"appid": i} for i in ids], "context": {"language": "turkish", "country_code": "TR"},
             "data_request": {"include_screenshots": True, "include_trailers": True, "include_basic_info": True}}
        try:
            r = sources.fetch("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" + urllib.parse.quote(json.dumps(q)))
        except Exception as e:
            sources.skipped("Steam görüntüleri", e)
            return {}
        now = int(time.time())
        out = {str(i): ["", [], "", "", now] for i in ids}
        for it in r.get("response", {}).get("store_items", []):
            adult = {3, 4} & set(it.get("content_descriptorids") or [])     # cinsel içerik: görüntü gösterilmez
            shots = [] if adult else [s["filename"] for s in (it.get("screenshots") or {}).get("all_ages_screenshots") or []][:SHOTS]
            film = poster = ""
            for t in [] if adult else (it.get("trailers") or {}).get("highlights") or []:
                film = next((a["cdn_path"] for a in t.get("adaptive_trailers") or [] if a.get("encoding") == "hls_h264"), "")
                if film and t.get("all_ages", True):
                    poster = (t.get("trailer_url_format") or "").replace("${FILENAME}", t.get("screenshot_medium") or "")
                    break
                film = ""
            out[str(it.get("id"))] = [(it.get("basic_info") or {}).get("short_description") or "", [s.removeprefix("steam/apps/") for s in shots], film, poster.removeprefix("steam/apps/"), now]
        return out

    found = {}
    with ThreadPoolExecutor(3) as ex:
        for part in ex.map(one, chunks):
            found.update(part)
    return found


def site(out, base="./"):
    """Arayüzü kopyalar. Masaüstüyle aynı index.html, app.js ve style.css; telefona özgü olanlar mobil/ klasöründen eklenir."""
    page = (WEB / "index.html").read_text("utf-8")
    head = (MOBILE / "bas.html").read_text("utf-8")
    page = re.sub(r'<html lang="tr"', '<html lang="tr" class="mobil"', re.sub(r"<head>.*</head>", lambda m: f"<head>\n{head}</head>", page, flags=re.S))
    page = page.replace('src="/', f'src="{base}').replace('href="/"', f'href="{base}"')
    files = {f.name: f.read_bytes() for f in MOBILE.iterdir() if f.name != "bas.html"}
    for name in SHARED:
        files[name] = (WEB / name).read_bytes()
    files["style.css"] = files["style.css"].replace(b"url(/", b"url(./")
    files["index.html"] = page.encode()
    stamp = hashlib.sha1(b"".join(k.encode() + files[k] for k in sorted(files))).hexdigest()[:10]
    shell = sorted(k for k in files if k not in ("sw.js", "OFL.txt"))
    files["sw.js"] = files["sw.js"].replace(b"/*KABUK*/", f'const KABUK = "ganimet-{stamp}", DOSYALAR = {json.dumps(["./", *shell])};'.encode())
    for name, body in files.items():
        (out / name).write_bytes(body)


def write(out, games, rate, at, seen):
    """seen: appid -> görüntü kaydı. Ayrıntılar 256 küçük dosyaya bölünür; telefon yalnızca açılan oyununkini indirir."""
    shutil.rmtree(out, ignore_errors=True)
    (out / "d").mkdir(parents=True)
    text = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()
    body = text(pack(games, rate, at))
    name = f"veri-{hashlib.sha1(body).hexdigest()[:12]}.json"
    (out / name).write_bytes(body)
    (out / "durum.json").write_bytes(text({"at": at, "veri": name}))
    parts = {f"{i:02x}": {} for i in range(256)}
    for g in games:
        m = seen.get(str(g["appid"]))
        if m and any(m[:3]):
            parts[g["id"][:2]][g["id"]] = [m[0][:400], *m[1:4]]
    for k, rows in parts.items():
        (out / "d" / f"{k}.json").write_bytes(text(rows))
    site(out)


def scan(store, minutes):
    """Sırası gelen bütün kaynakları tarar. Steam bölümleri beş dakika arayla sorulduğu için ilk tarama yarım saat sürer."""
    stop = time.time() + minutes * 60
    while True:
        store.refresh()
        now = time.time()
        due = [n for n, (_, every) in app.SOURCES.items() if n not in PERSONAL and now - store.updated.get(n, 0) > every
               and not (n in store.errors and now - store.tried.get(n, 0) < store.retry.get(n, app.RETRY_AFTER))]
        if not due or now > stop:
            return due
        time.sleep(10)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--dakika", type=float, default=0, help="taramaya ayrılan süre; 0 ise yalnızca eldeki veri yazılır")
    opts = ap.parse_args()
    store = app.Store()
    waiting = scan(store, opts.dakika) if opts.dakika else []
    store.offers = {k: v for k, v in store.offers.items() if k not in PERSONAL}
    store.rebuild()
    games, now = store.games, int(time.time())
    seen = app.load("media.json", {})
    wanted = {g["appid"] for g in games if g["appid"]}
    missing = sorted(i for i in wanted if seen.get(str(i), [0])[-1] < now - MEDIA_KEEP)
    seen = {k: v for k, v in seen.items() if int(k) in wanted} | media(missing)
    app.save("media.json", seen)
    report = f"{len(games)} oyun, {len(missing)} yeni görüntü" + (f"; sırada: {', '.join(waiting)}" if waiting else "") + "".join(f"; {n} hatası: {e[:80]}" for n, e in store.errors.items())
    print(f"::notice title=Tarama::{report}" if "GITHUB_ACTIONS" in app.os.environ else report)
    if len(games) < ENOUGH:
        sys.exit("Yeterli oyun yok, sayfa yenilenmedi.")
    write(opts.out, games, store.rate, now, seen)
