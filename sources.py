"""Mağaza kaynakları. Her fonksiyon ortak biçimde teklif (offer) listesi döndürür.

Bütün fiyatlar USD: Steam ve GOG Türkiye'ye USD satıyor, CheapShark ABD fiyatı veriyor.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ganimet/1.0"
UA_CHEAPSHARK = "GameDealsTracker/1.0 (desktop and web price list)"      # tarayıcıya benzeyen adı geri çeviriyor, programın kendini tanıtmasını istiyor

STEAM_PARTS = 5           # dilim sayısı
STEAM_SLICE = 20          # dilim başına sayfa, sayfa başına 100 oyun
GOG_MAX_PAGES = 80
TURKISH = 21              # Steam'in dil numarası
CHEAPSHARK_PAGES = {"25": 18}   # Epic'ten daha çok al
CHEAPSHARK_DEFAULT_PAGES = 3
# Steam (1) ve GOG (7) doğrudan kendi kaynağından geliyor.
CHEAPSHARK_STORES = {
    "25": "Epic Games", "13": "Ubisoft", "15": "Fanatical", "3": "Green Man Gaming",
    "2": "GamersGate", "23": "GameBillet", "27": "Gamesplanet", "30": "IndieGala",
    "21": "WinGameStore", "32": "AllYouPlay", "35": "DreamGame",
}

STEAM_GENRES = {
    19: "Aksiyon", 21: "Macera", 122: "RYO", 9: "Strateji", 599: "Simülasyon",
    699: "Yarış", 701: "Spor", 492: "Bağımsız", 1667: "Korku", 1664: "Bulmaca",
    3859: "Çok oyunculu", 1774: "Nişancı", 1663: "Nişancı", 1662: "Hayatta kalma",
    1695: "Açık dünya", 1625: "Platform",
}
GOG_GENRES = {
    "Action": "Aksiyon", "Adventure": "Macera", "Role-playing": "RYO", "JRPG": "RYO",
    "Strategy": "Strateji", "Simulation": "Simülasyon", "Racing": "Yarış", "Sports": "Spor",
    "Horror": "Korku", "Puzzle": "Bulmaca", "Shooter": "Nişancı", "Survival": "Hayatta kalma",
    "Open World": "Açık dünya", "Platformer": "Platform",
}


def fetch(url, retries=2):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA_CHEAPSHARK if url.startswith("https://www.cheapshark.com/") else UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if attempt == retries or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 30) if wait.isdigit() else 4 * (attempt + 1))
        except (OSError, ValueError):
            if attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))


def skipped(what, error):
    print(f"Atlandı: {what}: {error}", file=sys.stderr)


def offer(title, store, price, base, url, **extra):
    pct = round((1 - price / base) * 100) if base else (100 if price == 0 else 0)
    o = {
        "title": html.unescape(title).strip(), "store": store, "price": price, "base": base,
        "pct": pct, "url": url, "kind": "game", "img": "", "hero": "", "appid": None,
        "rating": None, "reviews": 0, "year": None, "genres": [], "end": None,
        "endExact": False, "start": None, "desc": "", "official": True, "region": "TR",
        "tr": None,     # Türkçe: 0 yok, 1 yazı, 2 seslendirme de var, None bilinmiyor
    }
    o.update(extra)
    return o


# ---------------------------------------------------------------- Steam

def _steam_rows(markup, games_only=True):
    out = []
    for row in markup.split("<a href=")[1:]:
        app = re.search(r'data-ds-itemkey="App_(\d+)"', row)
        title = re.search(r'class="title">(.*?)</span>', row, re.S)
        final = re.search(r'data-price-final="(\d+)"', row)
        if not (app and title and final):
            continue
        price = int(final.group(1)) / 100
        pct = re.search(r'data-discount="(\d+)"', row)
        pct = int(pct.group(1)) if pct else 0
        orig = re.search(r'discount_original_price">([^<]+)<', row)
        orig = re.sub(r"[^\d.]", "", orig.group(1)) if orig else ""
        base = float(orig) if orig else price
        if not price and 0 < pct < 100:     # Steam bazen 0 bildiriyor, gerçek fiyat indirim kutusunda
            shown = re.search(r'search_discount_block" data-price-final="(\d+)"', row)
            price = int(shown.group(1)) / 100 if shown and int(shown.group(1)) else round(base * (100 - pct) / 100, 2)
        # Paketle de satılıyorsa kutudaki indirim ve eski fiyat pakete ait; oyununki yaklaşık hesaplanır, _own_prices kesinini sorar.
        bundle = re.search(r'data-bundlediscount="(\d+)"', row)
        bundle = int(bundle.group(1)) if bundle else 0
        if 0 < bundle < 100 and pct < 100:
            pct = max(0, round(100 - (100 - pct) / (100 - bundle) * 100))
            base = round(price / (1 - pct / 100), 2)
        img = re.search(r'<img src="([^"]+)"', row)
        rev = re.search(r"(\d+)% of the ([\d,]+) user reviews", row)
        rel = re.search(r'search_released[^>]*>\s*([^<]*?)\s*<', row)
        year = re.search(r"\b(19|20)\d\d\b", rel.group(1)) if rel else None
        tags = re.search(r'data-ds-tagids="\[([\d,]*)\]"', row)
        genres = []
        for t in (tags.group(1).split(",") if tags and tags.group(1) else []):
            g = STEAM_GENRES.get(int(t))
            if g and g not in genres:
                genres.append(g)
        appid = int(app.group(1))
        o = offer(title.group(1), "Steam", price, base,
                  f"https://store.steampowered.com/app/{appid}/",
                  appid=appid, img=html.unescape(img.group(1)) if img else "",
                  rating=int(rev.group(1)) if rev else None,
                  reviews=int(rev.group(2).replace(",", "")) if rev else 0,
                  year=int(year.group(0)) if year else None, genres=genres,
                  kind="game" if games_only else "dlc")
        o["pct"] = pct
        if bundle:
            o["bundle"] = True
        out.append(o)
    return out


def _own_prices(rows):
    """Pakette indirimli oyunların kendi fiyatı ve indirimi; alınamazsa yaklaşık değer kalır."""
    ask = {str(o["appid"]): o for o in rows if o.pop("bundle", None)}
    if not ask:
        return rows
    try:
        got = fetch("https://store.steampowered.com/api/appdetails?cc=TR&filters=price_overview&appids=" + ",".join(ask), 1)
        for appid, o in ask.items():
            p = ((got.get(appid) or {}).get("data") or {}).get("price_overview") if got else None
            if p and p.get("currency") == "USD":
                o.update(price=p["final"] / 100, base=p["initial"] / 100, pct=p["discount_percent"])
            elif got and (got.get(appid) or {}).get("success") and not got[appid].get("data"):      # kendi fiyatı yok: ücretsiz oyun, indirim pakete ait
                o["pct"] = 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        skipped("Steam paket fiyatları", e)
    return rows


def _steam_search(params, retries=2):
    q = {"query": "", "infinite": 1, "cc": "TR", "l": "english", "specials": 1, **params}
    return fetch("https://store.steampowered.com/search/results/?" + urllib.parse.urlencode(q), retries)


def steam_deals(part):
    """Popülerlik sırasındaki listenin bir dilimi. Steam ~28 sayfadan sonra 429 verdiği için bölünüyor."""
    def page(i):
        time.sleep(0.5)
        return _steam_rows(_steam_search({"start": i * 100, "count": 100, "category1": 998}, 0)["results_html"])

    first = part * STEAM_SLICE
    with ThreadPoolExecutor(2) as ex:
        rows = [o for r in ex.map(page, range(first, first + STEAM_SLICE)) for o in r]
    return [o for o in _own_prices(rows) if o["pct"] > 0]


def steam_free():
    games = _steam_rows(_steam_search({"start": 0, "count": 100, "maxprice": "free", "category1": 998})["results_html"])
    ids = {o["appid"] for o in games}
    every = _steam_rows(_steam_search({"start": 0, "count": 100, "maxprice": "free"})["results_html"], False)
    return [o for o in games + [e for e in every if e["appid"] not in ids] if o["price"] == 0 and o["pct"] == 100]


# ---------------------------------------------------------------- Her zaman ücretsiz oyunlar

F2P_PAGES = 12
# Steam'de olmayan ya da artık verilmeyen büyükler. Epic ücretsiz oyunlarının listesini dışarıya vermiyor.
EPIC_F2P = (
    ("Fortnite", "fortnite", "offer/fn/FNBR_0308_Winterfest_2026_FN_Logo_EGS_Launcher_Blade_2560x1440_2560x1440-993d6472adf145a990272bdc6cdfd709", ["Nişancı", "Çok oyunculu", "Hayatta kalma"], 1),
    ("VALORANT", "valorant", "offer/cbd5b3d310a54b12bf3fe8c41994174f/EGS_VALORANT_RiotGames_S1_2560x1440-3f7a97d6442c4dd8bab8544872738fc0", ["Nişancı", "Çok oyunculu"], 2),
    ("League of Legends", "league-of-legends", "offer/24b9b5e323bc40eea252a10cdd3b2f10/EGS_LeagueofLegends_RiotGames_S1_2560x1440-47eb328eac5ddd63ebd096ded7d0d5ab", ["Strateji", "Çok oyunculu"], 2),
    ("Rocket League", "rocket-league", "offer/9773aa1aa54f4f7b80e44bef04986cea/EGS_RocketLeague_PsyonixLLC_S1_2560x1440-05a60a70d3064b3588329d8807eadf1f", ["Spor", "Yarış", "Çok oyunculu"], 1),
    ("Genshin Impact", "genshin-impact", "spt-assets/99dc46c68ea14324964a856d18dcac5b/genshin-impact-x3k0y.jpg", ["RYO", "Macera", "Açık dünya"], 1),
    ("Fall Guys", "fall-guys", "offer/50118b7f954e450f8823df1614b24e80/FGSS04_KeyArt_OfferImageLandscape_2560x1440_2560x1440-89c8edd4ffe307f5d760f286a28c3404", ["Platform", "Çok oyunculu"], None),
    ("Honkai: Star Rail", "honkai-star-rail", "spt-assets/6f3979ff608f42e286c83507a69b27f5/honkai-star-rail-1wjbg.jpg", ["RYO"], None),
)


def free_to_play():
    """Kampanya olmadan ücretsiz oynananlar. Steam'de on binlercesi var: yalnızca çok oynanan ya da sevilenler alınır."""
    def page(i):
        time.sleep(0.5)
        return _steam_rows(_steam_search({"start": i * 100, "count": 100, "maxprice": "free", "category1": 998, "specials": ""}, 0)["results_html"])

    with ThreadPoolExecutor(2) as ex:
        rows = [o for r in ex.map(page, range(F2P_PAGES)) for o in r]
    # Fiyatı yazanlar da ücretsiz: Steam yanlarında satılan paketi gösteriyor (Counter-Strike 2 gibi). İndirimdekiler ise ücretli oyun.
    out = {o["appid"]: o for o in rows if not o["pct"]
           and (o["reviews"] >= 20000 or o["reviews"] >= 500 and (o["rating"] or 0) >= 70)}
    if not out:
        raise ValueError("Steam ücretsiz oyun listesi boş geldi")
    try:
        gog = _gog_products(fetch(_gog_url({"order": "desc:trending", "price": "between:0,0", "productType": "in:game"}))["products"])
        gog = [o for o in gog if not o["price"] and not o["base"] and o["reviews"] >= 50 and (o["rating"] or 0) >= 70 and not re.search(r"\bdemo\b", o["title"], re.I)]
    except Exception as e:
        skipped("GOG ücretsiz oyunlar", e)
        gog = []
    epic = [offer(title, "Epic Games", 0.0, 0.0, f"https://store.epicgames.com/tr/p/{slug}", img=f"https://cdn1.epicgames.com/{img}?w=640&resize=1",
                  hero=f"https://cdn1.epicgames.com/{img}", genres=genres, tr=tr) for title, slug, img, genres, tr in EPIC_F2P]
    rows = [*out.values(), *gog, *epic]
    for o in rows:
        o.update(price=0.0, base=0.0, pct=0, f2p=True)
    return rows


PACK = re.compile(r"/steam/subs/(\d+)/")


def asset_key(appid, img):
    """Görsel kaydının anahtarı: oyunun numarası, paketlerde kapaktaki paket numarası."""
    pack = PACK.search(img or "")
    return "sub" + pack[1] if pack else str(appid or "")


def steam_assets(appids):
    """asset_key -> {img, img2, hero, hero2, tr, genres, rating, reviews, tool, at}; img2 ve hero2 iki kat çözünürlüklü olanlar, yoksa boş."""
    appids = [str(i) for i in appids]
    chunks = [appids[i:i + 100] for i in range(0, len(appids), 100)]

    def one(ids):
        q = {"ids": [{"packageid": int(i[3:])} if i.startswith("sub") else {"appid": int(i)} for i in ids],
             "context": {"language": "english", "country_code": "TR"},
             "data_request": {"include_assets": True, "include_supported_languages": True, "include_tag_count": 10, "include_reviews": True}}
        try:
            r = fetch("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
                      + urllib.parse.quote(json.dumps(q)))
        except Exception as e:
            skipped("Steam görselleri", e)
            return {}
        found = {i: {"img2": "", "hero2": "", "genres": [], "at": int(time.time())} for i in ids}       # mağazadan kalkmış olanlar her taramada yeniden sorulmasın
        for it in r.get("response", {}).get("store_items", []):
            a = it.get("assets") or {}
            fmt = a.get("asset_url_format")
            if not fmt:
                continue
            link = lambda f: "https://shared.fastly.steamstatic.com/store_item_assets/" + fmt.replace("${FILENAME}", f) if f else ""
            langs = it.get("supported_languages")
            tr = next((x for x in langs or [] if x.get("elanguage") == TURKISH), None)
            rev = (it.get("reviews") or {}).get("summary_filtered") or {}
            found[("sub" if it.get("item_type") == 1 else "") + str(it.get("id"))] = {
                "img": link(a.get("main_capsule") or a.get("header")),
                "img2": link(a.get("main_capsule_2x")) if a.get("main_capsule") else "",
                "hero": link(a.get("library_hero") or a.get("main_capsule_2x") or a.get("main_capsule")),
                "hero2": link(a.get("library_hero_2x")) if a.get("library_hero") else "",
                "tr": 2 if tr and tr.get("full_audio") else 1 if tr else 0 if langs else None, "at": int(time.time()),
                "genres": list(dict.fromkeys(STEAM_GENRES[t["tagid"]] for t in it.get("tags") or [] if t.get("tagid") in STEAM_GENRES)),
                "rating": rev.get("percent_positive"), "reviews": rev.get("review_count") or 0, "tool": it.get("type", 0) != 0,
            }
        return found

    out = {}
    with ThreadPoolExecutor(3) as ex:
        for part in ex.map(one, chunks):
            out.update(part)
    return out


# ---------------------------------------------------------------- GOG

def _gog_url(params):
    q = {"limit": 100, "productType": "in:game,pack", "countryCode": "TR",
         "currencyCode": "USD", "locale": "en-US", **params}
    return "https://catalog.gog.com/v1/catalog?" + urllib.parse.urlencode(q)


def _gog_products(products, turkish=None):
    """turkish: Türkçe destekli ürünlerin numaraları; bilinmiyorsa None."""
    out = []
    for p in products:
        pr = p.get("price") or {}
        try:
            price = float(pr["finalMoney"]["amount"])
            base = float(pr["baseMoney"]["amount"])
        except (KeyError, TypeError, ValueError):
            continue
        cover = re.sub(r"\.(png|jpg|webp)$", "", p.get("coverHorizontal") or "")
        genres = []
        for g in p.get("genres") or []:
            n = GOG_GENRES.get(g["name"])
            if n and n not in genres:
                genres.append(n)
        rel = (p.get("releaseDate") or "")[:4]
        out.append(offer(p["title"], "GOG", price, base, p["storeLink"],
                         img=cover + "_product_card_v2_mobile_slider_639.jpg" if cover else "",
                         hero=p.get("galaxyBackgroundImage") or "",
                         rating=(p.get("reviewsRating") or 0) * 2 or None,
                         reviews=p.get("reviewsCount") or 0,
                         year=int(rel) if rel.isdigit() else None, genres=genres,
                         tr=None if turkish is None else int(p["id"] in turkish)))
    return out


def _gog_turkish(params):
    """İndirimdeki Türkçe destekli ürünlerin numaraları; eksik okunursa None."""
    ids, page = set(), 1
    try:
        while True:
            r = fetch(_gog_url({**params, "languages": "in:tr", "page": page}))
            ids |= {p["id"] for p in r["products"]}
            if page >= min(r["pages"], GOG_MAX_PAGES):
                return ids or None
            page += 1
    except Exception as e:
        skipped("GOG Türkçe listesi", e)
        return None


def gog_deals():
    params = {"order": "desc:trending", "discounted": "eq:true"}
    first, turkish = fetch(_gog_url({**params, "page": 1})), _gog_turkish(params)

    def page(i):
        try:
            return _gog_products(fetch(_gog_url({**params, "page": i}))["products"], turkish)
        except Exception as e:
            skipped(f"GOG sayfa {i}", e)
            return []

    out = _gog_products(first["products"], turkish)
    with ThreadPoolExecutor(4) as ex:
        for rows in ex.map(page, range(2, min(first["pages"], GOG_MAX_PAGES) + 1)):
            out += rows
    return [o for o in out if o["pct"] > 0]


# ---------------------------------------------------------------- CheapShark

def _cheapshark(deals):
    out = []
    for d in deals:
        store = CHEAPSHARK_STORES.get(d["storeID"])
        if not store:
            continue
        rel = d.get("releaseDate") or 0
        out.append(offer(d["title"], store, float(d["salePrice"]), float(d["normalPrice"]),
                         "https://www.cheapshark.com/redirect?dealID=" + d["dealID"],
                         img=d.get("thumb") or "",
                         appid=int(d["steamAppID"]) if d.get("steamAppID") else None,
                         rating=int(d.get("steamRatingPercent") or 0) or None,
                         reviews=int(d.get("steamRatingCount") or 0),
                         year=datetime.fromtimestamp(rel, timezone.utc).year if rel > 0 else None,
                         official=False, region="US"))
    return out


def price_low(title, appid=None):
    """Kayıtlı en düşük fiyat (ABD mağazaları): {price, date} ya da bilinmiyorsa None."""
    base = "https://www.cheapshark.com/api/1.0/games?"
    same = lambda a, b: re.sub(r"\W", "", a).lower() == re.sub(r"\W", "", b).lower()
    found = fetch(base + urllib.parse.urlencode({"steamAppID": appid}), 0) if appid else []
    if not found:
        rows = fetch(base + urllib.parse.urlencode({"title": title, "exact": 1}), 0)
        found = [r for r in rows if same(r["external"], title)]
    if not found:
        return None
    low = fetch(base + urllib.parse.urlencode({"id": found[0]["gameID"]}), 0).get("cheapestPriceEver") or {}
    return {"price": float(low["price"]), "date": low.get("date")} if low.get("price") else None


def media(title, appid=None):
    """Steam'deki fragman, ekran görüntüleri ve kısa tanıtım; oyun Steam'de yoksa None."""
    same = lambda a, b: re.sub(r"\W", "", a).lower() == re.sub(r"\W", "", b).lower()
    if not appid:
        q = urllib.parse.urlencode({"term": title, "l": "english", "cc": "TR"})
        rows = fetch("https://store.steampowered.com/api/storesearch/?" + q, 0).get("items", [])
        appid = next((int(i["id"]) for i in rows if same(i["name"], title)), None)
        if not appid:
            return None
    d = (fetch(f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=TR&l=turkish", 0) or {}).get(str(appid)) or {}
    d = d.get("data") if d.get("success") else None
    if not d:
        return None
    adult = bool({3, 4} & set((d.get("content_descriptors") or {}).get("ids") or []))       # cinsel içerik: görüntü gösterilmez
    movies = sorted((m for m in d.get("movies") or [] if m.get("hls_h264")), key=lambda m: not m.get("highlight"))
    return {
        "url": f"https://store.steampowered.com/app/{appid}/", "adult": adult,
        "desc": html.unescape(d.get("short_description") or ""),
        "video": None if adult or not movies else {"name": movies[0]["name"], "poster": movies[0].get("thumbnail") or "", "hls": movies[0]["hls_h264"]},
        "shots": [] if adult else [{"thumb": s["path_thumbnail"], "full": s["path_full"]} for s in (d.get("screenshots") or [])[:10]],
    }


def cheapshark_deals(sid):
    out = []
    for page in range(CHEAPSHARK_PAGES.get(sid, CHEAPSHARK_DEFAULT_PAGES)):
        try:
            rows = fetch(f"https://www.cheapshark.com/api/1.0/deals?storeID={sid}&onSale=1&pageSize=60&pageNumber={page}", 0)
        except Exception as e:
            if not out:
                raise
            skipped(f"CheapShark {CHEAPSHARK_STORES[sid]} sayfa {page} ve sonrası", e)
            break
        out += _cheapshark(rows)
        if len(rows) < 60:
            break
        time.sleep(1)
    return [o for o in out if o["pct"] > 0]


# ---------------------------------------------------------------- Bedava kaynakları

def epic_free():
    data = fetch("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=tr&country=TR&allowCountries=TR")
    out = []
    now = datetime.now(timezone.utc).isoformat()
    for e in data["data"]["Catalog"]["searchStore"]["elements"]:
        promos = e.get("promotions") or {}
        windows = [w for key in ("promotionalOffers", "upcomingPromotionalOffers")
                   for block in promos.get(key) or [] for w in block["promotionalOffers"]
                   if w["discountSetting"]["discountPercentage"] == 0]
        windows = [w for w in windows if not w["endDate"] or w["endDate"] > now]
        if not windows:
            continue
        w = min(windows, key=lambda x: x["startDate"])
        imgs = {i["type"]: i["url"] for i in e.get("keyImages") or []}
        wide = imgs.get("OfferImageWide") or imgs.get("DieselStoreFrontWide") or imgs.get("Thumbnail") or ""
        maps = (e.get("catalogNs") or {}).get("mappings") or e.get("offerMappings") or []
        slug = maps[0]["pageSlug"] if maps else e.get("productSlug") or ""
        slug = slug.replace("/home", "")
        url = "https://store.epicgames.com/tr/"
        url += f"p/{slug}" if re.fullmatch(r"[\w-]+", slug) else "free-games"
        out.append(offer(e["title"], "Epic Games", 0.0, 0.0, url,
                         img=wide + "?w=640&resize=1" if wide else "", hero=wide, desc=e.get("description") or "",
                         start=w["startDate"], end=w["endDate"], endExact=True, pct=100))
    return out


GIFT_KEEP = 365 * 86400     # listede yıllar önceki kodlar da duruyor; çoğu tükenmiş
STEAM_KEY = "Steam anahtarı"      # Steam'de değil, başka bir sitede üyelikle dağıtılan anahtar


def gamerpower_free():
    names = [("Epic Games Store", "Epic Games"), ("Steam", "Steam"), ("GOG", "GOG"), ("Itch.io", "itch.io")]
    out = []
    for g in fetch("https://www.gamerpower.com/api/giveaways"):
        plats = g["platforms"]
        if "PC" not in plats or g["type"] == "Other":
            continue
        m = re.search(r"\(([^()]*)\)\s*(?:Key\s*)?Giveaway\s*$", g["title"], re.I)
        title = re.sub(r"\s*(\([^()]*\))?\s*(DLC\s*)?((Steam|Epic|GOG)?\s*Key\s*)?Giveaway\s*$", "", g["title"], flags=re.I)
        kind = "game" if g["type"] in ("Game", "Early Access") and not re.search(r"\b(playtest|beta|demo)\b", g["title"], re.I) else "dlc"
        store = next((n for p, n in names if p in plats), None)
        if not store:
            shop = m.group(1).strip() if m else ""
            store = "IndieGala" if "indiegala" in shop.lower() else shop if kind == "game" and re.fullmatch(r"[\w .'-]{2,20}", shop) else "Diğer"
        elif store == "Steam" and re.search(r"\bKey\s+Giveaway\s*$", g["title"], re.I):
            store = STEAM_KEY
        # Hediyeler sayfası: deneme sürümü, Steam anahtarı ya da oyun içi hediye. Mağazanın bedava verdiği oyunlar Bedava'da.
        beta = g["type"] == "Early Access" or re.search(r"\b(playtest|beta|demo)\b", g["title"], re.I)
        gift = "beta" if beta else "key" if store == STEAM_KEY else "item" if kind == "dlc" else ""
        try:
            at = int(datetime.strptime(g.get("published_date") or "", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            at = 0
        if gift and at and time.time() - at > GIFT_KEEP:
            continue
        worth = re.sub(r"[^\d.]", "", g.get("worth") or "")
        end = g.get("end_date")
        out.append(offer(title, store, 0.0, float(worth) if worth else 0.0, g["open_giveaway_url"],
                         img=g.get("image") or "", hero=g.get("image") or "", desc=html.unescape(g.get("description") or ""),
                         kind=kind, gift=gift, at=at,
                         end=end.replace(" ", "T") if end and end != "N/A" else None,
                         pct=100, official=False))
    return out


# ---------------------------------------------------------------- Canlı arama ve kur

def _steam_playable_free(appids):
    """Fiyatı yazmayanlardan gerçekten ücretsiz oynananlar; ötekiler henüz çıkmamış ya da satıştan kalkmış."""
    q = {"ids": [{"appid": i} for i in appids], "context": {"language": "english", "country_code": "TR"}, "data_request": {"include_release": True}}
    r = fetch("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" + urllib.parse.quote(json.dumps(q)), 0)
    return {i.get("appid") for i in r["response"].get("store_items", []) if i.get("is_free") and not (i.get("release") or {}).get("is_coming_soon")}


def live_search(term):
    """İndirimde olsun olmasın bütün mağazalarda arar."""
    def steam():
        q = urllib.parse.urlencode({"term": term, "l": "english", "cc": "TR"})
        out = []
        for i in fetch("https://store.steampowered.com/api/storesearch/?" + q, 0).get("items", []):
            p = i.get("price") or {"initial": 0, "final": 0}
            o = offer(i["name"], "Steam", p["final"] / 100, p["initial"] / 100,
                      f"https://store.steampowered.com/app/{int(i['id'])}/", appid=int(i["id"]), img=i.get("tiny_image") or "")
            if not p["initial"]:
                o["pct"] = 0    # hep ücretsiz oyun; kampanya değil
            out.append(o)
        blank = {o["appid"] for o in out if not o["price"] and not o["pct"]}
        try:
            free = _steam_playable_free(blank) if blank else set()
        except Exception as e:      # bilinmiyorsa "ücretsiz" demektense gösterme
            skipped("Steam ücretsiz bilgisi", e)
            return [o for o in out if o["appid"] not in blank]
        for o in out:
            if o["appid"] in blank - free:
                o["unpriced"] = True
        return out

    def gog():
        out = _gog_products(fetch(_gog_url({"limit": 20, "query": "like:" + term, "order": "desc:score"}), 0)["products"])
        for o in out:
            if not o["base"]:
                o["pct"] = 0
        return out

    def others():
        return _cheapshark(fetch("https://www.cheapshark.com/api/1.0/deals?" + urllib.parse.urlencode({"title": term, "pageSize": 60}), 0))

    def safe(fn):
        try:
            return fn(), None
        except Exception as e:
            return [], f"{fn.__name__}: {e}"

    with ThreadPoolExecutor(3) as ex:
        parts = list(ex.map(safe, (steam, gog, others)))
    return [o for rows, _ in parts for o in rows], [err for _, err in parts if err]


def usd_try():
    return float(fetch("https://open.er-api.com/v6/latest/USD")["rates"]["TRY"])
