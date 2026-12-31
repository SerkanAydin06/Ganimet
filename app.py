"""Ganimet: bedava ve indirimli oyunları tek ekranda toplayan yerel uygulama."""
import argparse
import functools
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import account
import library
import sources

VERSION = "1.18.1"
ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
# Paketlenmiş uygulama verisini kullanıcı klasöründe tutar; güncelleme silmesin.
DATA = Path(os.environ["LOCALAPPDATA"]) / "Ganimet" if getattr(sys, "frozen", False) else ROOT / "data"
APP_ID = "Ganimet.Masaustu"
PORT = 8787
FREE_EVERY = 30 * 60
DEALS_EVERY = 6 * 3600
MAJOR = {"Steam", "Epic Games", "GOG", "Ubisoft"}

SOURCES = {     # ad: (fonksiyon, yenileme aralığı)
    "Epic bedava": (sources.epic_free, FREE_EVERY),
    "GamerPower": (sources.gamerpower_free, FREE_EVERY),
    "Steam bedava": (sources.steam_free, FREE_EVERY),
    "GOG": (sources.gog_deals, DEALS_EVERY),
}
STEAM = [f"Steam {i + 1}" for i in range(sources.STEAM_PARTS)]
for i, name in enumerate(STEAM):
    SOURCES[name] = (functools.partial(sources.steam_deals, i), DEALS_EVERY)
F2P = "Ücretsiz oyunlar"
SOURCES[F2P] = (sources.free_to_play, 24 * 3600)
SHOPS = list(sources.CHEAPSHARK_STORES.values())
LOUD = {"Steam", "GOG", *SHOPS}     # bedavaları bildirilen mağazalar; ötekiler (itch.io, anahtar siteleri...) yalnızca listede görünür
for sid, name in sources.CHEAPSHARK_STORES.items():
    SOURCES[name] = (functools.partial(sources.cheapshark_deals, sid), DEALS_EVERY)
# İstek sınırı olan servisler: her seferinde bir parça, aralarında en az bu kadar saniye.
QUEUES = [([*STEAM, F2P], 5 * 60), (SHOPS, 50)]
WISHLIST = "İstek listesi"
SOURCES[WISHLIST] = (lambda: STORE.sync_account(), 3600)
HEARTS = "Kalpler"      # kalple eklenen oyunların güncel Steam fiyatı
SOURCES[HEARTS] = (lambda: account.wishlist_offers(STORE.heart_appids()), 3600)
BLOCK_PAUSE = 20 * 60   # 429 sonrası en az bekleme
ASSET_KEEP = 30 * 86400  # görsel ve dil bilgisini tazeleme aralığı
LOW_KEEP = 24 * 3600     # en düşük fiyat bilgisini saklama süresi
SETTINGS = {"small": False, "free": True, "wish": True, "remind": 3, "epic": True, "inapp": True}     # bildirimler; remind: bitmeden kaç saat önce, 0 kapalı; epic: Epic kütüphanesi işaretlensin mi; inapp: mağazalar kendi uygulamasında açılsın mı
REMIND_HOURS = (0, 1, 3, 12, 24)
STALE = 3 * 86400       # bu kadar süredir yenilenemeyen kaynağın fiyatları gösterilmez
SEEN_KEEP = 21 * 86400  # kampanya biteli bu kadar olduysa yeniden gelince yine bildirilir
KEEP = {"favs.json", "claims.json", "settings.json"}    # yeniden oluşturulamayanlar; yedeğiyle birlikte yazılır
RETRY_AFTER = 10 * 60   # hata veren kaynağı yeniden deneme
RETRY_OFFLINE = 60      # internet yoksa (uykudan yeni uyanınca da olur) daha sık


def load(name, default):
    try:
        return json.loads((DATA / name).read_text("utf-8"))
    except OSError:
        return default
    except ValueError:      # elektrik kesilmesi gibi bir nedenle bozulmuş
        print("Bozuk dosya:", name, file=sys.stderr)
        return load(name + ".yedek", default) if name in KEEP else default


SAVING = threading.Lock()


def save(name, value):
    text = json.dumps(value, ensure_ascii=False)
    if name in KEEP:
        save(name + ".yedek", value)
    with SAVING:
        (DATA / name).parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA / (name + ".tmp")
        for attempt in range(40):       # dosyayı o an okuyan biri (virüs tarayıcı gibi) varsa Windows izin vermez
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                    f.flush()
                    os.fsync(f.fileno())
                return os.replace(tmp, DATA / name)
            except PermissionError:
                if attempt == 39:
                    raise
                time.sleep(0.05)


def leave():
    """Hemen kapanır. Yoksa Python süren indirmelerin bitmesini bekler; güncelleme ve kaldırma dosyaları kilitli bulur."""
    with SAVING:        # yarım kayıt kalmasın
        os._exit(0)


def norm(title):
    t = unicodedata.normalize("NFKD", re.sub("[™®©]", "", title)).lower()
    return "".join(c for c in t if c.isalnum())


def parse_time(value):
    """Yalnızca kesin (UTC) tarihler için; belirsiz olanlar None."""
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return d.replace(tzinfo=d.tzinfo or timezone.utc).timestamp()
    except (AttributeError, ValueError):
        return None


def clean_backup(data):
    """Dosyadan gelen listeleri doğrular; tanınmayan ya da bozuk her şeyi atar."""
    text = lambda v, n=200: v[:n] if isinstance(v, str) else ""
    link = lambda v: v[:2000] if isinstance(v, str) and v.startswith("https://") else ""
    number = lambda v, top: v if type(v) in (int, float) and math.isfinite(v) and 0 <= v <= top else 0
    if not isinstance(data, dict) or data.get("app") != "Ganimet":
        raise ValueError("Bu dosya Ganimet’ten kaydedilmemiş.")
    rows = lambda k: ((i, r) for i, r in (data[k].items() if isinstance(data.get(k), dict) else ())
                      if re.fullmatch(r"[0-9a-f]{12}", i) and isinstance(r, dict) and text(r.get("title")))
    favs, claims = {}, {}
    for i, r in rows("favs"):
        favs[i] = {"title": text(r["title"]), "appid": r["appid"] if type(r.get("appid")) is int else None}
        if number(r.get("target"), 1000):
            favs[i]["target"] = r["target"]
    for i, r in rows("claims"):
        claims[i] = {"title": text(r["title"]), "appid": r["appid"] if type(r.get("appid")) is int else None, "store": text(r.get("store")),
                     "url": link(r.get("url")), "worth": number(r.get("worth"), 1e5), "img": link(r.get("img")), "thumb": link(r.get("thumb")),
                     "at": int(number(r.get("at"), 4e9))}
    settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}
    return favs, claims, {k: v for k, v in settings.items() if valid_setting(k, v)}


def valid_setting(k, v):
    return k in ("free", "wish", "epic", "inapp", "small") and type(v) is bool or k == "remind" and type(v) is int and v in REMIND_HOURS


ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}


def matcher(q):
    """Aramadaki her sözcük başlıktaki bir sözcüğün başı olmalı, sayılar aynen: "red dead 2". "II" ile "2" aynıdır, bitişik yazılan da bulunur: "reddead"."""
    words = [w for w in map(norm, q.split()) if w]
    whole, words = "".join(words), [ROMAN.get(w, w) for w in words]

    def fits(title):
        if whole in norm(title):
            return True
        have = [ROMAN.get(t, t) for t in map(norm, re.split(r"[\s:/–—-]+", title))]
        return all(any(t == w if w.isdigit() else t.startswith(w) for t in have) for w in words)
    return fits


def pending(o, now):
    return bool(o["start"]) and (parse_time(o["start"]) or 0) > now


def free_now(o, now):
    return o["price"] == 0 and o["pct"] == 100 and not pending(o, now)


def score(g):
    popularity = math.log10(g["reviews"] + 1) / 6
    return (g["rating"] or 50) / 100 * popularity * (0.35 + g["pct"] / 100)


def focus(g, hits, now):
    """Oyunu, aranan koşula uyan tekliflerin en iyisiyle gösterir: Steam seçiliyken karttaki fiyat Steam'inki olmalı."""
    best = hits[0]
    if best is g["offers"][0]:
        return g
    g = {**g, "offers": hits + [o for o in g["offers"] if o not in hits], "soon": pending(best, now), "free": best["price"] == 0 and best["pct"] == 100,
         **{k: best[k] for k in ("price", "base", "pct")}}
    return {**g, "score": score(g)}


def group_offers(offers, assets):
    """Aynı oyunun farklı mağazalardaki tekliflerini tek kayıtta birleştirir."""
    groups, now = {}, time.time()
    # Resmi kaynaklar önce: başlık, bitiş saati ve bölge fiyatı onlardan gelsin. CheapShark (US) en sonda: ek paketleri oyundan ayırmıyor.
    for o in sorted(offers, key=lambda o: (not o["official"], o["region"] == "US")):
        end = parse_time(o["end"])
        if end and end < now:
            continue
        key = norm(o["title"]) or o["title"]
        g = groups.get(key)
        if g and g["appid"] and o["appid"] and g["appid"] != o["appid"]:
            key += f"#{o['appid']}"
            g = groups.get(key)
        if not g:
            g = groups[key] = {
                "id": hashlib.sha1(key.encode()).hexdigest()[:12], "title": o["title"], "kind": o["kind"],
                "appid": None, "img": "", "thumb": "", "hero": "", "rating": None, "reviews": 0,
                "year": None, "genres": [], "desc": "", "tr": None, "gift": "", "at": 0, "offers": {},
            }
        for f in ("appid", "hero", "year", "genres", "desc"):
            g[f] = g[f] or o[f]
        g["gift"], g["at"] = g["gift"] or o.get("gift", ""), g["at"] or o.get("at", 0)
        if o["kind"] == "game" and o["region"] != "US":
            g["kind"] = "game"
        if o.get("tr") is not None:     # bir mağazada Türkçe olması yeter
            g["tr"] = max(o["tr"], g["tr"] or 0)
        if o["reviews"] > g["reviews"]:
            g["rating"], g["reviews"] = o["rating"], o["reviews"]
        g["img"] = g["img"] or o["img"]
        if o["base"] and o["price"] == 0:
            g["worth"] = o["base"]
        old = g["offers"].get(o["store"])
        # Aynı mağaza iki kaynaktan geldiyse ucuz olan kalır; eşitlikte resmi kaynak.
        if not old or o["price"] < old["price"]:
            g["offers"][o["store"]] = {k: o[k] for k in
                                       ("store", "price", "base", "pct", "url", "end", "endExact", "start", "region")} | {k: True for k in ("f2p", "unpriced") if o.get(k)}
        elif not old["base"] and o["base"]:
            old["base"] = o["base"]
    out = []
    for g in groups.values():
        a = assets.get(sources.asset_key(g["appid"], g["img"])) or {}
        if a.get("tr") is not None:
            g["tr"] = max(a["tr"], g["tr"] or 0)
        g["thumb"] = g["img"]
        g["img"] = a.get("img") or g["img"]
        g["hero"] = a.get("hero") or g["hero"] or g["img"]
        g["img2"], g["hero2"] = a.get("img2") or "", a.get("hero2") or ""
        # Henüz başlamamış teklif bedava da olsa sona: en iyi fiyat şu an geçerli olandır.
        g["offers"] = sorted(g["offers"].values(), key=lambda x: (pending(x, now), x.get("unpriced", False), x["price"], -x["pct"]))
        started = [o for o in g["offers"] if not pending(o, now)]
        g["soon"] = not started
        g["upcoming"] = len(started) < len(g["offers"])
        best = (started or g["offers"])[0]
        g["price"], g["base"] = best["price"], best["base"]
        g["pct"] = best["pct"]
        g["free"] = best["price"] == 0 and best["pct"] == 100
        g["score"] = score(g)
        out.append(g)
    return out


class Me:
    """Kullanıcının istek listesi ve sahip oldukları; oyunları buna göre işaretler."""

    def __init__(self, acc=None, favs=None, installed=((), ()), claims=None, small=False):
        acc, self.favs = acc or {}, favs or {}
        self.wish, self.own = set(acc.get("wishlist", [])), set(acc.get("owned", [])) | set(installed[0])
        self.titles = {norm(t) for t in installed[1]}
        self.hearts = {f["appid"] for f in self.favs.values() if f.get("appid")}
        self.claims, self.small = claims or {}, small
        self.claim_apps = {c["appid"] for c in self.claims.values() if c.get("appid")}

    def claimed(self, g):
        return g["id"] in self.claims or g["appid"] in self.claim_apps

    def fav(self, g):
        return g["id"] in self.favs or g["appid"] in self.hearts

    def wants(self, g):
        return g["appid"] in self.wish or self.fav(g)

    def target(self, g):
        f = self.favs.get(g["id"]) or g["appid"] and next((f for f in self.favs.values() if f.get("appid") == g["appid"]), None)
        return f.get("target") if f else None

    def due(self, g):
        """Bildirime değer mi: hedef varsa fiyat ona inince, yoksa her indirimde."""
        if g["soon"] or not self.wants(g) or self.claimed(g):
            return False
        goal = self.target(g)
        return g["price"] <= goal if goal else g["pct"] > 0

    def key(self, g):
        goal = self.target(g)
        return f"hedef:{g['id']}:{goal}:{g['price']}" if goal else f"istek:{g['id']}:{g['pct']}"

    def owned(self, g):
        return g["appid"] in self.own or self.claimed(g) or bool(self.titles) and norm(g["title"]) in self.titles

    def fine(self, g, o):
        """Küçük mağazaların (itch.io, IndieGala...) bedavaları çoğunlukla amatör işi: yalnızca Steam'de çok beğenilenler gösterilir."""
        return (self.small or o["store"] in MAJOR or o["price"] > 0 or o["pct"] < 100 or g["kind"] != "game"
                or (g["rating"] or 0) >= 80 and g["reviews"] >= 500)

    def got(self, g):
        """Bedava dağıtımı kaçırmış sayılmaz: Aldım denmiş, Steam'de var ya da dağıtım yalnızca Epic'te ve orada zaten var."""
        now, free = time.time(), [o for o in g["offers"] if o["price"] == 0 and o["pct"] == 100]
        free = [o for o in free if not pending(o, now)] or free
        return self.claimed(g) or g["appid"] in self.own or self.owned(g) and all(o["store"] == "Epic Games" for o in free)

    def mark(self, g):
        return {**g, "wish": g["appid"] in self.wish, "owned": self.owned(g), "got": self.got(g)}


class Store:
    def __init__(self):
        cache = load("cache.json", {})
        self.offers = {k: v for k, v in cache.get("offers", {}).items() if k in SOURCES}
        self.updated = cache.get("updated", {})
        if cache.get("version") != VERSION:     # yeni sürüm fiyatları daha doğru okuyor olabilir: eskiler dursun ama hemen yeniden taransın
            now = time.time()
            self.updated = {k: min(t, now - SOURCES[k][1] - 1) for k, t in self.updated.items() if k in SOURCES}
        self.rate = cache.get("rate")
        self.assets = load("assets.json", {})
        self.errors, self.busy, self.tried, self.retry = {}, set(), {}, {}
        self.queue_at = {}
        self.account = load("account.json", {})
        if self.account.get("key") and "games" not in self.account:     # 1.11 öncesi: oyun adları hiç alınmamış
            self.updated.pop(WISHLIST, None)
        self.favs = load("favs.json", {})       # oyun kimliği -> {title, appid}
        self.installed, self.epic = ((), ()), None      # epic: Epic hesabındaki oyunlar, bulunamazsa None
        self.claims = load("claims.json", {})   # "Aldım" denenler: oyun kimliği -> {title, appid, store, worth, img, url, at}
        self.settings = {**SETTINGS, **load("settings.json", {})}
        self.lows, self.lows_pause = load("lows.json", {}), 0
        self.media_cache = {}
        self.lock = threading.RLock()
        self.notify_lock = threading.Lock()
        self.games, self.rev, self.next_change = [], 0, math.inf
        self.rebuild()

    def rebuild(self):
        with self.lock:
            now = time.time()
            offers = [o for name, rows in self.offers.items() if now - self.updated.get(name, now) < STALE for o in rows]
            self.games = group_offers(offers, self.assets)
            times = (parse_time(o[k]) for o in offers for k in ("start", "end") if o[k])
            self.next_change = min((t for t in times if t and t > now), default=math.inf)
            self.rev += 1

    def current(self):
        """Süresi dolan ya da başlayan kampanya varsa listeyi taramayı beklemeden yeniler."""
        if time.time() >= self.next_change:
            self.rebuild()
        return self.games

    def persist(self):
        with self.lock:
            save("cache.json", {"version": VERSION, "offers": self.offers, "updated": self.updated, "rate": self.rate})

    def run_source(self, name):
        with self.lock:
            if name in self.busy:
                return
            self.busy.add(name)
            self.tried[name] = time.time()
        try:
            rows = SOURCES[name][0]()
            with self.lock:
                self.offers[name] = rows
                self.updated[name] = time.time()
                self.errors.pop(name, None)
        except Exception as e:      # bir kaynak bozulursa eski verisi kalır, diğerleri sürer
            with self.lock:
                self.errors[name] = f"{type(e).__name__}: {e}"
                self.retry[name] = RETRY_OFFLINE if isinstance(e, OSError) and not hasattr(e, "code") else RETRY_AFTER
                if getattr(e, "code", None) == 429:     # sınıra takıldı: aynı servisin tüm sırasını beklet
                    wait = e.headers.get("Retry-After") or ""
                    pause = max(int(wait) if wait.isdigit() else 0, BLOCK_PAUSE)
                    for i, (names, _) in enumerate(QUEUES):
                        if name in names:
                            self.queue_at[i] = time.time() + pause
        finally:
            with self.lock:
                self.busy.discard(name)
        self.rebuild()

    def sync_account(self):
        while True:     # eşitleme sürerken hesap ya da anahtar değiştiyse yenisiyle baştan
            acc = self.account
            if not acc:
                return []
            key = acc.get("key")
            rows = self.read_account(acc, key)
            if rows is not None:
                return rows

    def read_account(self, acc, key):
        wish = account.wishlist(acc["steamid"])
        rows = account.wishlist_offers(wish)
        own, games, problem = acc.get("owned", []), acc.get("games", []), None
        name, avatar = account.profile(acc["steamid"]) or (acc["name"], acc["avatar"])     # girişte okunamadıysa burada düzelir
        if key:
            try:
                games = account.owned(acc["steamid"], account.unseal(key))
                own = [g["appid"] for g in games]
            except Exception as e:      # anahtar adreste gittiği için hata metni gösterilmez
                problem = "Steam anahtarı kabul etmedi." if getattr(e, "code", 0) in (401, 403) else "Kütüphane şu an okunamadı."
        with self.lock:
            if self.account is not acc or acc.get("key") != key:
                return None
            acc.update(name=name, avatar=avatar, wishlist=wish, owned=own, games=games, problem=problem, synced=time.time())
            save("account.json", acc)
        return rows

    def login(self, steamid):
        found = account.profile(steamid)
        with self.lock:
            old = self.account if self.account.get("steamid") == steamid else {}
            name, avatar = found or (old.get("name", "Steam hesabı"), old.get("avatar", ""))
            self.account = {**old, "steamid": steamid, "name": name, "avatar": avatar}
            save("account.json", self.account)
        self.resync()

    def logout(self):
        with self.lock:
            self.account = {}
            (DATA / "account.json").unlink(missing_ok=True)
            self.offers.pop(WISHLIST, None)
            self.errors.pop(WISHLIST, None)
        self.rebuild()
        self.persist()

    def me(self):
        apps, titles = self.installed
        return Me(self.account, self.favs, (apps, [*titles, *(r["title"] for r in self.epic or ())] if self.settings["epic"] else titles), self.claims, small=self.settings["small"])

    def scan_library(self):
        self.installed = library.steam_appids(), library.epic_titles()
        self.epic = library.epic_library() or self.epic      # launcher dosyayı yazarken okunamazsa eldeki kalsın

    def shelf(self):
        """Sahip olunan bütün oyunlar, indirimde olmasalar da: [{id, title, lib, mins, dlc, ...}]. İki mağazada da olan tek kayıttır."""
        epic = [*(self.epic or ()), *({"title": t} for t in self.installed[1])] if self.settings["epic"] else ()
        steam = [r for r in self.account.get("games", ()) if r["title"]]
        with self.lock:
            games, me = self.games, self.me()
        ready = {*map(str, self.installed[0])}, {norm(t) for t in self.installed[1]}
        by_id, by_app = {g["id"]: g for g in games}, {g["appid"]: g for g in games if g["appid"]}
        out = {}
        for store, r in [*(("Steam", r) for r in steam), *(("Epic Games", r) for r in epic)]:
            key = norm(r["title"]) or r["title"]
            row = out.get(key)
            if not row:
                gid, appid = hashlib.sha1(key.encode()).hexdigest()[:12], r.get("appid")
                a = self.assets.get(str(appid)) or {}
                header = f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg" if appid else ""
                blank = {"id": gid, "title": r["title"], "kind": "game", "appid": appid, "img": a.get("img") or r.get("img") or header,
                         "thumb": header or r.get("img") or "", "hero": a.get("hero") or r.get("img") or header, "img2": a.get("img2") or "",
                         "hero2": a.get("hero2") or "", "rating": None, "reviews": 0, "year": None, "genres": [], "desc": "", "tr": a.get("tr"),
                         "offers": [], "price": 0, "base": 0, "pct": 0, "free": False, "soon": False, "upcoming": False, "score": 0}
                row = out[key] = {**me.mark(by_app.get(appid) or by_id.get(gid) or blank), "title": r["title"], "owned": True, "lib": [], "mins": 0, "dlc": bool(r.get("dlc")), "play": {}, "tool": bool(a.get("tool"))}
                if a.get("genres") and not row["genres"]:
                    row["genres"] = a["genres"]
                if a.get("rating") is not None and row["rating"] is None:
                    row["rating"], row["reviews"] = a["rating"], a["reviews"]
            if store not in row["lib"]:
                row["lib"].append(store)
                row["mins"] += r.get("mins", 0)
                code = str(r["appid"]) if store == "Steam" else r.get("play")
                if code:
                    row["play"][store] = {"code": code, "ready": code in ready[0] if store == "Steam" else key in ready[1]}
            row["dlc"] = row["dlc"] and bool(r.get("dlc"))
        return sorted(out.values(), key=lambda g: norm(g["title"]))

    def set_claims(self, items, on):
        """Bedava alınan oyunları kaydeder ya da geri alır; değerleri listedeki kayıttan okunur."""
        with self.lock:
            known = {g["id"]: g for g in self.games}
            claims = dict(self.claims)
            for f in items:
                g = known.get(f["id"])
                if not on:
                    claims.pop(f["id"], None)
                elif g and g["free"] and f["id"] not in claims:
                    o = next(o for o in g["offers"] if o["price"] == 0 and o["pct"] == 100)
                    claims[g["id"]] = {"title": g["title"], "appid": g["appid"], "store": o["store"], "url": o["url"],
                                       "worth": g["base"] or g.get("worth") or 0, "img": g["img"], "thumb": g["thumb"], "at": int(time.time())}
            self.claims = claims
            save("claims.json", claims)

    def backup(self):
        """Başka bilgisayara taşınacak listeler. Steam hesabı ve anahtarı bilerek dışarıda."""
        return {"app": "Ganimet", "version": VERSION, "favs": self.favs, "claims": self.claims, "settings": self.settings}

    def restore(self, data):
        """Dosyadakileri var olanlara ekler; aynı oyun ikisinde de varsa buradaki kalır."""
        favs, claims, settings = clean_backup(data)
        with self.lock:
            new = set(favs) - set(self.favs), set(claims) - set(self.claims)
            self.favs, self.claims = {**favs, **self.favs}, {**claims, **self.claims}
            save("favs.json", self.favs)
            save("claims.json", self.claims)
        self.set_settings(settings)
        threading.Thread(target=self.sync_hearts, args=(new[0],), daemon=True).start()
        return {"favs": len(new[0]), "claims": len(new[1])}

    def media(self, title, appid):
        """Fragman ve görüntüler; uygulama açık kaldıkça saklanır."""
        key = str(appid or norm(title))
        if key not in self.media_cache:
            found = sources.media(title, appid)
            if len(self.media_cache) > 300:
                self.media_cache = {}
            self.media_cache[key] = found
        return self.media_cache[key]

    def set_settings(self, new):
        with self.lock:
            self.settings = {**self.settings, **new}
            save("settings.json", self.settings)

    def heart_appids(self):
        with self.lock:
            return sorted({f["appid"] for f in self.favs.values() if f.get("appid")})

    def set_hearts(self, items, on):
        """items: [{id, title, appid}]. Kalpleri ekler ya da kaldırır, fiyatlarını arka planda getirir."""
        with self.lock:
            known = {g["id"]: g for g in self.games}
            for f in items:
                appid = f["appid"] or known.get(f["id"], {}).get("appid")
                if on:
                    self.favs[f["id"]] = {**self.favs.get(f["id"], {}), "title": f["title"], "appid": appid}
                else:
                    self.favs = {k: v for k, v in self.favs.items() if k != f["id"] and not (appid and v.get("appid") == appid)}
            save("favs.json", self.favs)
        threading.Thread(target=self.sync_hearts, args=({f["id"] for f in items} if on else set(),), daemon=True).start()

    def set_target(self, item, goal):
        """Hedef fiyatı kaydeder; oyun listede yoksa ekler. goal None ise hedefi kaldırır."""
        with self.lock:
            key = item["id"] if item["id"] in self.favs else next(
                (k for k, v in self.favs.items() if item["appid"] and v.get("appid") == item["appid"]), item["id"])
            entry = {"title": item["title"], "appid": item["appid"], **self.favs.get(key, {})}
            entry.pop("target", None)
            self.favs = {**self.favs, key: {**entry, "target": goal} if goal else entry}
            save("favs.json", self.favs)
        threading.Thread(target=self.sync_hearts, args=({item["id"]},), daemon=True).start()

    def low(self, title, appid):
        """Oyunun kayıtlı en düşük fiyatı; bir gün saklanır. Servis sınır koyarsa bir süre sorulmaz."""
        key, now = str(appid or norm(title)), time.time()
        old = self.lows.get(key)
        if old and now - old["at"] < LOW_KEEP:
            return old["low"]
        if now < self.lows_pause:
            raise RuntimeError("fiyat geçmişi servisi meşgul")
        try:
            low = sources.price_low(title, appid)
        except Exception as e:
            if getattr(e, "code", None) == 429:
                self.lows_pause = now + BLOCK_PAUSE
            raise
        with self.lock:
            self.lows = {k: v for k, v in self.lows.items() if now - v["at"] < LOW_KEEP} | {key: {"at": now, "low": low}}
            save("lows.json", self.lows)
        return low

    @staticmethod
    def seen():
        """Bildirilenler: anahtar -> son görüldüğü an; hiç bildirim yapılmadıysa None."""
        raw = load("seen.json", None)
        return dict.fromkeys(raw, time.time()) if isinstance(raw, list) else raw     # 1.6.0 ve öncesi liste tutuyordu

    def mute(self, fresh):
        """Kalplenirken zaten görünen indirim için ayrıca bildirim gitmesin."""
        with self.notify_lock:
            me = self.me()
            keys = {me.key(g) for g in self.games if g["id"] in fresh and me.due(g)}
            seen = self.seen()
            if keys and seen is not None:
                save("seen.json", {**seen, **dict.fromkeys(keys, time.time())})

    def sync_hearts(self, fresh):
        self.mute(fresh)
        while True:
            ids = self.heart_appids()
            if ids:
                self.run_source(HEARTS)
            else:
                with self.lock:
                    self.offers.pop(HEARTS, None)
                    self.errors.pop(HEARTS, None)
                self.rebuild()
            if ids == self.heart_appids():
                break
        self.mute(fresh)        # fiyatı ancak şimdi gelenler için
        self.fetch_assets()
        self.persist()

    def resync(self):
        self.updated.pop(WISHLIST, None)
        self.errors.pop(WISHLIST, None)
        threading.Thread(target=self.refresh, daemon=True).start()

    def refresh(self, force=False):
        now = time.time()
        due = [n for n, (_, every) in SOURCES.items()
               if (force or now - self.updated.get(n, 0) > every)
               and (n != WISHLIST or self.account) and (n != HEARTS or self.heart_appids())
               and not (not force and n in self.errors and now - self.tried.get(n, 0) < self.retry.get(n, RETRY_AFTER))]
        for i, (names, gap) in enumerate(QUEUES):
            waiting = sorted((n for n in due if n in names), key=lambda n: self.updated.get(n, 0))
            due = [n for n in due if n not in names]
            if waiting and now - self.queue_at.get(i, 0) > gap:
                self.queue_at[i] = now
                due.append(waiting[0])
        if not due:
            return
        try:
            self.rate = sources.usd_try()
        except Exception as e:
            print("Kur alınamadı:", e, file=sys.stderr)
        with ThreadPoolExecutor(len(due)) as ex:
            list(ex.map(self.run_source, due))
        self.fetch_assets()
        self.persist()
        self.announce()

    def fetch_assets(self):
        old = time.time() - ASSET_KEEP
        mine = {str(i) for i in self.account.get("owned", ())}
        # img2: 1.9 öncesindeki kayıtlar küçük kapaklı. genres: kütüphanedekilerin türü ve puanı 1.18'le geldi
        have = lambda k, a: "img2" in a and a.get("at", 0) >= old and (k not in mine or "genres" in a)
        keys = ({sources.asset_key(g["appid"], g["thumb"]) for g in self.games} | mine) - {""}
        missing = {k for k in keys if not have(k, self.assets.get(k, {}))}
        if missing:
            found = sources.steam_assets(missing)
            found = {k: a if "img" in a else {**a, **self.assets.get(k, {}), "at": a["at"]} for k, a in found.items()}     # mağazadan kalkan oyunun eski kapağı dursun
            with self.lock:
                self.assets = {k: a for k, a in self.assets.items() if a.get("at", 0) >= old - ASSET_KEEP} | found      # çoktandır görünmeyenler atılır
                save("assets.json", self.assets)
            self.rebuild()

    def announce(self):
        say_free = toast if self.settings["free"] else lambda *a: None      # kapalıyken de görüldü sayılır, açınca birikmez
        say_wish = toast if self.settings["wish"] else lambda *a: None
        with self.notify_lock:
            seen, now, me = self.seen(), time.time(), self.me()
            current = {f"{g['id']}:{o['store']}": g for g in self.games
                       if g["free"] and not g["soon"] and g["kind"] == "game"
                       for o in g["offers"] if free_now(o, now) and o["store"] in LOUD and me.fine(g, o)}
            deals = {me.key(g): g for g in self.games if me.due(g)}
            current = {k: g for k, g in current.items() if not me.wants(g) and not me.got(g)}     # bunların kendi bildirimi var
            seen = seen or {}
            new_deals = [g for k, g in deals.items() if k not in seen]
            fresh = {k: g for k, g in current.items() if k not in seen}
            active = dict.fromkeys([*deals, *current], now)
            if active or seen:
                save("seen.json", {k: t for k, t in seen.items() if now - t < SEEN_KEEP} | active)
            if new_deals:
                if len(new_deals) > 3:
                    top = sorted(new_deals, key=lambda g: -g["pct"])[:3]
                    say_wish(f"İstek listende {len(new_deals)} oyun ucuzladı", ", ".join(f"{g['title']} ${g['price']:.2f}" for g in top))
                else:
                    for g in new_deals:
                        best, goal = g["offers"][0], me.target(g)
                        shop, us = best["store"], " (ABD fiyatı)" if best["region"] == "US" else ""
                        if g["free"]:
                            say_wish(f"İstek listenden: {g['title']}", f"{shop} üzerinde şu an bedava.")
                        elif goal:
                            say_wish(f"Hedef fiyata indi: {g['title']}", f"{shop}: ${g['price']:.2f}{us}. Hedefin ${goal:.2f} idi.")
                        else:
                            say_wish(f"İstek listenden: {g['title']}", f"{shop}: %{g['pct']} indirimle ${g['price']:.2f}{us}")
            if not fresh:
                return
            games = list({g["id"]: g for g in fresh.values()}.values())
            if len(games) > 3:
                say_free(f"{len(games)} bedava oyun var", ", ".join(g["title"] for g in games[:4]))
            else:
                for g in games:
                    shops = ", ".join(o["store"] for o in g["offers"] if free_now(o, now))
                    say_free(f"Bedava: {g['title']}", f"{shops} üzerinden hesabına ekleyebilirsin.")

    def remind(self):
        """Alınmamış bedava oyunları bitmeden haber verir; bitiş saati bilinmiyorsa son gün 10.00'dan sonra."""
        hours = self.settings["remind"]
        with self.notify_lock:
            seen = self.seen()
            if not hours or seen is None:
                return
            me, now, today, due = self.me(), time.time(), datetime.now(), {}
            for g in self.current():
                if not g["free"] or g["soon"] or g["kind"] != "game" or me.got(g):
                    continue
                for o in g["offers"]:
                    if not free_now(o, now) or not o["end"] or o["store"] not in LOUD or not me.fine(g, o):
                        continue
                    left = (parse_time(o["end"]) or 0) - now if o["endExact"] else None
                    if 0 < left <= hours * 3600 if left is not None else o["end"][:10] == f"{today:%Y-%m-%d}" and today.hour >= 10:
                        key = f"bitis:{g['id']}:{o['store']}:{o['end'][:10]}"
                        if key not in seen:
                            due[key] = (g, o, left)
            if not due:
                return
            save("seen.json", {**seen, **dict.fromkeys(due, now)})
            if len(due) > 3:
                toast(f"{len(due)} bedava oyunun süresi doluyor", ", ".join(g["title"] for g, _, _ in list(due.values())[:4]))
                return
            for g, o, left in due.values():
                when = "bugün son gün" if left is None else f"{round(left / 3600)} saat kaldı" if left > 5400 else f"{max(1, round(left / 60))} dakika kaldı"
                toast(f"Kaçırma: {g['title']}", f"{o['store']} üzerinde bedava, {when}.")

    def loop(self):
        while True:
            try:
                self.scan_library()
                self.refresh()
            except Exception as e:
                print("Yenileme hatası:", e, file=sys.stderr)
            try:
                self.remind()
            except Exception as e:
                print("Hatırlatma hatası:", e, file=sys.stderr)
            time.sleep(60)


# Metinler dış kaynaktan geldiği için betiğe gömülmez, ortam değişkeniyle geçer.
TOAST = r"""
[void][Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]
$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t=$x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:GANIMET_TITLE))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:GANIMET_BODY))
$x.DocumentElement.SetAttribute('activationType','protocol')
$x.DocumentElement.SetAttribute('launch',$env:GANIMET_URL)
$id=$env:GANIMET_APPID
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


def toast(title, body):
    if os.name != "nt" or not ARGS.notify:
        return
    env = {**os.environ, "GANIMET_TITLE": title, "GANIMET_BODY": body,
           "GANIMET_URL": "ganimet:ac" if ARGS.desktop else f"http://127.0.0.1:{ARGS.port}/",
           "GANIMET_APPID": APP_ID if ARGS.desktop and getattr(sys, "frozen", False)
           else r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST], env=env,
                           creationflags=0x08000000, timeout=30, capture_output=True)
        if r.returncode or r.stderr:
            print("Bildirim hatası:", r.stderr.decode("utf-8", "replace")[:300], file=sys.stderr)
    except (OSError, subprocess.TimeoutExpired) as e:
        print("Bildirim gönderilemedi:", e, file=sys.stderr)


SORTS = {
    # Büyük mağazaların bedavaları başta; az bilinenler "Bedava" sekmesinde.
    "onerilen": lambda g: (-(g["free"] and any(o["price"] == 0 and o["pct"] == 100 and o["store"] in MAJOR for o in g["offers"])), -g["score"]),
    "indirim": lambda g: (-g["pct"], -g["score"]),
    "ucuz": lambda g: (g["price"], -g["score"]),
    "puan": lambda g: (-(g["rating"] or 0) if g["reviews"] >= 50 else 0, -g["reviews"]),
    "populer": lambda g: -g["reviews"],
    "yeni": lambda g: (-(g["year"] or 0), -g["score"]),
}


def visible(games, view, me, now):
    """Sayfadaki oyunlar ve her birinin o sayfaya uyan teklifleri: Bedava'da yalnızca bedava veren mağazalar sayılır."""
    if view == "istek":     # kalple eklenenler indirimde olmasa da görünür
        rows = ((g, g["offers"] if me.fav(g) else [o for o in g["offers"] if o["pct"] > 0]) for g in games if me.wants(g))
    elif view == "yakinda":
        rows = ((g, [o for o in g["offers"] if pending(o, now)]) for g in games if g["upcoming"])
    elif view == "takvim":      # şu an bedava olanlar ve duyurulmuş olanlar
        rows = ((g, [o for o in g["offers"] if free_now(o, now) or pending(o, now)]) for g in games if (g["free"] or g["upcoming"]) and not me.claimed(g))
    elif view == "hediye":      # anahtarlar, oyun içi hediyeler ve deneme sürümleri
        rows = ((g, [o for o in g["offers"] if free_now(o, now)]) for g in games if (g["gift"] or g["kind"] == "dlc") and not me.claimed(g))
    elif view == "ucretsiz":    # kampanya değil, her zaman ücretsiz
        rows = ((g, [o for o in g["offers"] if o.get("f2p")]) for g in games)
    elif view == "bedava":
        rows = ((g, [o for o in g["offers"] if free_now(o, now)]) for g in games if g["free"] and not me.claimed(g))
    else:
        rows = ((g, [o for o in g["offers"] if o["pct"] > 0 and not pending(o, now)]) for g in games if not (g["free"] and me.claimed(g)))
    if view not in ("istek", "hediye"):
        rows = ((g, [o for o in hits if me.fine(g, o)]) for g, hits in rows)
    return [(g, hits) for g, hits in rows if hits]


def query(games, p, me=None):
    me, now = me or Me(), time.time()
    def num(name, default):
        try:
            value = float(p[name])
            return value if math.isfinite(value) else default
        except (KeyError, ValueError):
            return default

    view = p.get("view", "hepsi")
    rows = visible(games, view, me, now)
    if norm(p.get("q", "")):
        fits = matcher(p["q"])
        rows = [(g, hits) for g, hits in rows if fits(g["title"])]
    min_pct, max_price, min_rating = num("pct", 0), num("max", 1e9), num("rating", 0)
    genre, dlc = p.get("genre"), p.get("dlc") == "1"
    rows = [(g, [o for o in hits if o["pct"] >= min_pct and o["price"] <= max_price]) for g, hits in rows
            if (g["rating"] or 0) >= min_rating and (not genre or genre in g["genres"])
            and (p.get("tr") != "1" or g["tr"])
            and (dlc or view in ("istek", "hediye") or g["kind"] == "game")
            and not (p.get("hideowned") == "1" and me.owned(g))]
    counts = {}
    for _, hits in rows:
        for o in hits:
            counts[o["store"]] = counts.get(o["store"], 0) + 1
    stores = set(filter(None, p.get("stores", "").split("|")))
    if stores:
        rows = [(g, [o for o in hits if o["store"] in stores]) for g, hits in rows]
    rows = [focus(g, hits, now) for g, hits in rows if hits]
    rows.sort(key=SORTS.get(p.get("sort"), SORTS["onerilen"]))
    if view == "ucretsiz" and p.get("sort", "onerilen") == "onerilen":      # Epic'in büyükleri puansız geliyor, en sona düşmesinler
        rows.sort(key=lambda g: -max(g["score"], 0.29 if g["offers"][0]["store"] == "Epic Games" else 0))
    if view == "hediye":
        rows.sort(key=lambda g: -g["at"])
    if view == "istek":
        rows.sort(key=lambda g: g["pct"] == 0)
    if view == "hepsi" and p.get("sort", "onerilen") == "onerilen":     # sahip olunan bedavalar en başı kaplamasın
        rows.sort(key=lambda g: SORTS["onerilen"](g) if not (g["free"] and me.got(g)) else (0, -g["score"]))
    if view == "bedava":        # zaten sahip olunanlar sona
        rows.sort(key=me.got)
    offset, limit = max(0, int(num("offset", 0))), min(120, max(1, int(num("limit", 48))))
    return {"total": len(rows), "stores": counts, "games": [me.mark(g) for g in rows[offset:offset + limit]]}


DONE = """<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><title>Ganimet</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#11141f;color:#f4f2ec;font:18px 'Segoe UI',sans-serif">
<main style="max-width:420px;padding:24px;text-align:center"><img src="/icon.svg" width="64" height="64" alt=""><p>%s</p></main>"""


class Handler(BaseHTTPRequestHandler):
    TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".woff2": "font/woff2"}

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")     # başka bir site sayfayı kendi içinde gösterip tıklatamasın
        self.end_headers()
        self.wfile.write(body)

    def go(self, where):
        self.send_response(302)
        self.send_header("Location", where)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def local(self):
        """Başka sitelerin bu sunucuya erişmesini engeller (DNS rebinding / CSRF)."""
        hosts = {f"127.0.0.1:{ARGS.port}", f"localhost:{ARGS.port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (not origin or urlparse(origin).netloc in hosts)

    def do_GET(self):
        if not self.local():
            return self.send(403, {"error": "yasak"})
        url = urlparse(self.path)
        p = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/api/games":
                return self.send(200, query(STORE.current(), p, STORE.me()))
            if url.path == "/api/library":
                return self.send(200, STORE.shelf())
            if url.path == "/api/hearts":
                return self.send(200, STORE.favs)
            if url.path == "/api/claims":
                return self.send(200, STORE.claims)
            if url.path == "/api/settings":
                return self.send(200, self.settings())
            if url.path == "/api/backup":
                return self.send(200, STORE.backup())
            if url.path == "/api/media":
                appid = p.get("appid", "")
                return self.send(200, {"media": STORE.media(p.get("title", "")[:200], int(appid) if appid.isdigit() else None)})
            if url.path == "/api/low":
                appid = p.get("appid", "")
                return self.send(200, {"low": STORE.low(p.get("title", "")[:200], int(appid) if appid.isdigit() else None)})
            if url.path == "/api/status":
                return self.send(200, self.status())
            if url.path == "/auth/steam":
                return self.go(account.login_url(self.headers["Host"]))
            if url.path == "/auth/steam/return":
                try:
                    steamid = account.verify(p)
                except OSError as e:        # Steam'e ulaşılamadı: hata metni yerine "yeniden dene" sayfası
                    print("Steam girişi doğrulanamadı:", e, file=sys.stderr)
                    steamid = None
                if steamid:
                    STORE.login(steamid)
                if ARGS.desktop:        # giriş tarayıcıda yapıldı, uygulama kendi penceresinde
                    if steamid and "show" in HOOKS:
                        HOOKS["show"]()
                    text = "Steam hesabın bağlandı. Bu sekmeyi kapatıp Ganimet’e dönebilirsin." if steamid else "Steam girişi tamamlanmadı. Ganimet’ten yeniden dene."
                    return self.send(200, DONE.replace("%s", text).encode(), "text/html")
                return self.go("/#giris-tamam" if steamid else "/#giris-olmadi")
            if url.path == "/api/search":
                rows, errors = sources.live_search(p.get("q", "")[:80]) if len(p.get("q", "")) > 1 else ([], [])
                games = group_offers(rows, STORE.assets)
                fits = matcher(p.get("q", ""))
                games.sort(key=lambda g: (not fits(g["title"]), -g["reviews"]))
                me = STORE.me()
                return self.send(200, {"games": [me.mark(g) for g in games[:40]], "errors": errors})
            name = "index.html" if url.path == "/" else url.path.lstrip("/")
            file = (WEB / name).resolve()
            if file.parent == WEB and file.suffix in self.TYPES and file.is_file():
                return self.send(200, file.read_bytes(), self.TYPES[file.suffix])
            self.send(404, {"error": "bulunamadı"})
        except (ConnectionError, TimeoutError):
            pass
        except Exception as e:
            self.send(500, {"error": str(e)})

    def do_POST(self):
        try:        # gövde okunmadan yanıt verilirse Windows bağlantıyı koparabiliyor
            size = self.headers.get("Content-Length", "")
            self.rfile = io.BytesIO(self.rfile.read(min(int(size), 8 << 20) if size.isdigit() else 0))
            if not self.local():
                return self.send(403, {"error": "yasak"})
            return self.post()
        except (ConnectionError, TimeoutError):
            return None
        except Exception as e:      # disk dolu gibi: sayfa bağlantı koptu sanmasın
            print("İstek hatası:", self.path, type(e).__name__, e, file=sys.stderr)
            return self.send(500, {"error": "İşlem tamamlanamadı. Yeniden dene."})

    def post(self):
        if self.path == "/api/refresh":
            if not STORE.busy:
                threading.Thread(target=STORE.refresh, args=(True,), daemon=True).start()
            return self.send(202, {"ok": True})
        if self.path in ("/api/hearts/add", "/api/hearts/remove", "/api/hearts/target", "/api/claims/add", "/api/claims/remove"):
            size = self.headers.get("Content-Length", "0")
            try:
                body = json.loads(self.rfile.read(min(int(size), 1 << 20)))
                items = [{"id": f["id"], "title": str(f["title"])[:200], "appid": f["appid"] if type(f.get("appid")) is int else None}
                         for f in body if re.fullmatch(r"[0-9a-f]{12}", f["id"])]
            except (ValueError, KeyError, TypeError):
                return self.send(400, {"error": "geçersiz istek"})
            if self.path.startswith("/api/claims"):
                STORE.set_claims(items, self.path.endswith("add"))
                return self.send(200, STORE.claims)
            if self.path.endswith("target"):
                goal = body[0].get("target") if len(items) == len(body) == 1 else ""
                if goal is not None and not (type(goal) in (int, float) and 0 < goal <= 1000):
                    return self.send(400, {"error": "Hedef 0 ile 1000 dolar arasında olmalı."})
                STORE.set_target(items[0], round(goal, 2) if goal else None)
            else:
                STORE.set_hearts(items, self.path.endswith("add"))
            return self.send(200, STORE.favs)
        if self.path == "/api/settings":
            size = self.headers.get("Content-Length", "0")
            try:
                new = json.loads(self.rfile.read(min(int(size), 1000)))
                ok = isinstance(new, dict) and all(
                    k == "autostart" and type(v) is bool or valid_setting(k, v) for k, v in new.items())
            except ValueError:
                ok = False
            if not ok:
                return self.send(400, {"error": "geçersiz ayar"})
            start_with = new.pop("autostart", None)
            if start_with is not None and "autostart" in HOOKS and HOOKS["autostart"]() != start_with:
                HOOKS["toggle_autostart"]()
            STORE.set_settings(new)
            return self.send(200, self.settings())
        if self.path == "/api/restore":
            size = self.headers.get("Content-Length", "0")
            try:
                return self.send(200, STORE.restore(json.loads(self.rfile.read(min(int(size), 8 << 20)))))
            except (ValueError, RecursionError) as e:
                text = str(e) if str(e).startswith("Bu dosya") else "Dosya okunamadı. Ganimet’ten kaydettiğin dosyayı seç."
                return self.send(400, {"error": text})
        if self.path == "/api/settings/test":
            threading.Thread(target=toast, args=("Bildirimler çalışıyor", "Ganimet sana buradan haber verecek."), daemon=True).start()
            return self.send(202, {"ok": True})
        if self.path == "/api/account/logout":
            STORE.logout()
            return self.send(200, {"ok": True})
        if self.path == "/api/account/sync" and STORE.account:
            STORE.resync()
            return self.send(202, {"ok": True})
        if self.path == "/api/account/key" and STORE.account:
            size = self.headers.get("Content-Length", "0")
            key = self.rfile.read(min(int(size) if size.isdigit() else 0, 200)).decode("utf-8", "replace").strip()
            if key and not re.fullmatch(r"[0-9A-Fa-f]{32}", key):
                return self.send(400, {"error": "Anahtar 32 karakter olmalı ve yalnızca 0-9 ile A-F içermeli."})
            with STORE.lock:
                STORE.account.update(key=account.seal(key) if key else None, problem=None)
                if not key:
                    STORE.account["owned"] = STORE.account["games"] = []
                save("account.json", STORE.account)
            STORE.resync()
            return self.send(202, {"ok": True})
        if self.path == "/api/open" and "open" in HOOKS:
            size = self.headers.get("Content-Length", "0")
            url = self.rfile.read(min(int(size) if size.isdigit() else 0, 2000)).decode("utf-8", "replace")
            if not re.fullmatch(r"https://[^\s\"<>\\^`{|}]+", url):
                return self.send(400, {"error": "geçersiz adres"})
            return self.send(200, {"app": HOOKS["open"](url, STORE.settings["inapp"])})
        if self.path == "/api/play" and "play" in HOOKS:      # başlatma adresi sayfadan değil, kütüphaneden gelir
            size = self.headers.get("Content-Length", "0")
            try:
                body = json.loads(self.rfile.read(min(int(size), 1000)))
                game = next(g for g in STORE.shelf() if g["id"] == body["id"])
                p = game["play"][body["store"]]
            except (ValueError, KeyError, TypeError, StopIteration):
                return self.send(400, {"error": "geçersiz istek"})
            return self.send(200, {"ok": HOOKS["play"](body["store"], p["code"], p["ready"])})
        if self.path == "/api/show" and "show" in HOOKS:
            HOOKS["show"]()
            return self.send(200, {"ok": True})
        if self.path == "/api/update" and "update" in HOOKS and UPDATE["ready"]:
            self.send(202, {"ok": True})
            threading.Thread(target=HOOKS["update"], daemon=True).start()
            return None
        if self.path == "/api/update/check" and "check" in HOOKS:
            HOOKS["check"]()
            return self.send(202, {"ok": True})
        if self.path == "/api/quit":
            self.send(200, {"ok": True})
            threading.Thread(target=HOOKS.get("quit", self.server.shutdown), daemon=True).start()
            return None
        self.send(404, {"error": "bulunamadı"})

    def settings(self):
        return {**{k: STORE.settings[k] for k in SETTINGS}, "autostart": HOOKS["autostart"]() if "autostart" in HOOKS else None}

    def status(self):
        acc, me = STORE.account, STORE.me()
        now, games = time.time(), STORE.current()
        live = [g for g, _ in visible(games, "hepsi", me, now) if g["kind"] == "game"]
        wish = set(acc.get("wishlist", []))
        epic = {norm(r["title"]) for r in STORE.epic or ()}
        genres = {}
        for g in live:
            for n in g["genres"]:
                genres[n] = genres.get(n, 0) + 1
        return {
            "account": None if not acc else {
                "name": acc["name"], "avatar": acc["avatar"], "synced": acc.get("synced"), "problem": acc.get("problem"),
                "wishlist": len(wish), "owned": len(acc.get("owned", [])), "hasKey": bool(acc.get("key")),
                "deals": sum(g["appid"] in wish and g["pct"] > 0 and not g["soon"] for g in STORE.games)},
            "epic": None if STORE.epic is None else {"on": STORE.settings["epic"], "count": len(STORE.epic), "listed": sum(norm(g["title"]) in epic for g in STORE.games)},
            "version": VERSION, "update": UPDATE["ready"], "updateState": UPDATE["state"], "updateChecked": UPDATE["checked"],
            "busy": sorted(STORE.busy), "errors": dict(STORE.errors), "rate": STORE.rate,
            "rev": STORE.rev, "updated": max(STORE.updated.values(), default=None),
            "wish": query(STORE.games, {"view": "istek"}, me)["total"], "anyOwned": bool(me.own or me.titles or me.claims), "claims": len(me.claims), "library": sum(not g["dlc"] for g in STORE.shelf()),
            "total": len(live), "free": sum(g["kind"] == "game" for g, _ in visible(games, "bedava", me, now)),
            "f2p": len(visible(games, "ucretsiz", me, now)),
            "gifts": len(visible(games, "hediye", me, now)),
            "soon": sum(g["upcoming"] for g in STORE.games),
            "genres": sorted(genres, key=genres.get, reverse=True),
        }


class Server(ThreadingHTTPServer):
    allow_reuse_address = False     # Windows'ta aynı portu ikinci kez açmasın
    daemon_threads = True


def start(port, notify=True, desktop=False):
    """Sunucuyu ve taramayı başlatır; port doluysa None döner."""
    global STORE
    ARGS.port, ARGS.notify, ARGS.desktop = port, notify, desktop
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        return None
    STORE = Store()
    threading.Thread(target=STORE.loop, daemon=True).start()
    return server


ARGS = argparse.Namespace(port=PORT, notify=False, desktop=False)
HOOKS = {}      # masaüstü penceresi "show", "quit" ve "update" işlevlerini buraya koyar
# ready: kurulmayı bekleyen sürüm; state: checking, downloading, installing, current, error; checked: son denetim
UPDATE = {"ready": None, "state": None, "checked": None}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", dest="browser", action="store_false")
    ap.add_argument("--no-notify", dest="notify", action="store_false")
    opts = ap.parse_args()
    if sys.stdout is None:      # pythonw konsolsuz çalışır
        DATA.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(DATA / "log.txt", "w", encoding="utf-8", buffering=1)
    address = f"http://127.0.0.1:{opts.port}/"
    server = start(opts.port, opts.notify)
    if opts.browser:
        webbrowser.open(address)
    if server:
        print("Ganimet hazır:", address)
        server.serve_forever()
