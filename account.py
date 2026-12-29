"""Steam hesabı: OpenID girişi, istek listesi ve isteğe bağlı kütüphane.

Şifre bu uygulamaya hiç gelmez. Steam yalnızca doğrulanmış SteamID'yi geri gönderir.
"""
import base64
import ctypes
import json
import re
import secrets
import time
import urllib.parse
import urllib.request

import sources

OPENID = "https://steamcommunity.com/openid/login"
_pending = {}       # state -> (oluşturulma zamanı, dönüş adresi)


def login_url(host):
    now = time.time()
    for k in [k for k, (t, _) in _pending.items() if now - t > 900]:
        del _pending[k]
    state = secrets.token_urlsafe(24)
    back = f"http://{host}/auth/steam/return?state={state}"
    _pending[state] = (now, back)
    ident = "http://specs.openid.net/auth/2.0/identifier_select"
    return OPENID + "?" + urllib.parse.urlencode({
        "openid.ns": "http://specs.openid.net/auth/2.0", "openid.mode": "checkid_setup",
        "openid.return_to": back, "openid.realm": f"http://{host}/",
        "openid.identity": ident, "openid.claimed_id": ident})


def verify(p):
    """Dönüş isteğini Steam'e doğrulatır; geçerliyse SteamID, değilse None."""
    started, back = _pending.pop(p.get("state", ""), (0, None))
    m = re.fullmatch(r"https://steamcommunity\.com/openid/id/(\d{17})", p.get("openid.claimed_id", ""))
    if (not back or time.time() - started > 900 or not m or p.get("openid.mode") != "id_res"
            or p.get("openid.op_endpoint") != OPENID or p.get("openid.return_to") != back
            or p.get("openid.identity") != p.get("openid.claimed_id")
            or not {"claimed_id", "identity", "return_to", "op_endpoint"} <= set(p.get("openid.signed", "").split(","))):
        return None
    form = {k: v for k, v in p.items() if k.startswith("openid.")}
    form["openid.mode"] = "check_authentication"
    req = urllib.request.Request(OPENID, urllib.parse.urlencode(form).encode(), {"User-Agent": sources.UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        lines = r.read().decode("utf-8", "replace").splitlines()
    return m.group(1) if "is_valid:true" in lines else None


def profile(steamid):
    """(ad, resim adresi); okunamazsa None."""
    req = urllib.request.Request(f"https://steamcommunity.com/profiles/{steamid}/?xml=1", headers={"User-Agent": sources.UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            text = r.read().decode("utf-8", "replace")
    except OSError:
        return None
    name = re.search(r"<steamID><!\[CDATA\[(.*?)\]\]>", text, re.S)
    pic = re.search(r"<avatarMedium><!\[CDATA\[(https://.*?)\]\]>", text)
    return (name.group(1), pic.group(1) if pic else "") if name else None


def wishlist(steamid):
    r = sources.fetch(f"https://api.steampowered.com/IWishlistService/GetWishlist/v1/?steamid={steamid}")
    return [i["appid"] for i in r.get("response", {}).get("items", [])]


def owned(steamid, key):
    """[{appid, title, mins}]: kütüphanedeki oyunlar ve oynama süreleri."""
    q = urllib.parse.urlencode({"key": key, "steamid": steamid, "include_played_free_games": 1, "include_appinfo": 1})
    r = sources.fetch("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?" + q, 0)
    return [{"appid": g["appid"], "title": g.get("name") or "", "mins": g.get("playtime_forever") or 0} for g in r.get("response", {}).get("games", [])]


def wishlist_offers(appids):
    """İstek listesindeki her oyun, indirimde olmasa da güncel Steam fiyatıyla."""
    out = []
    for i in range(0, len(appids), 100):
        q = {"ids": [{"appid": a} for a in appids[i:i + 100]],
             "context": {"language": "english", "country_code": "TR"},
             "data_request": {"include_reviews": True, "include_release": True}}
        r = sources.fetch("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
                          + urllib.parse.quote(json.dumps(q)))
        for it in r.get("response", {}).get("store_items", []):
            buy = it.get("best_purchase_option")
            if not it.get("name") or not buy:       # henüz satışta değil ya da hep ücretsiz
                continue
            price = int(buy["final_price_in_cents"]) / 100
            rev = (it.get("reviews") or {}).get("summary_filtered") or {}
            rel = (it.get("release") or {}).get("steam_release_date") or 0
            ends = [d["discount_end_date"] for d in buy.get("active_discounts") or [] if d.get("discount_end_date")]
            o = sources.offer(it["name"], "Steam", price, int(buy.get("original_price_in_cents") or buy["final_price_in_cents"]) / 100,
                              f"https://store.steampowered.com/app/{int(it['appid'])}/", appid=int(it["appid"]),
                              rating=rev.get("percent_positive"), reviews=rev.get("review_count") or 0,
                              year=time.gmtime(rel).tm_year if rel else None,
                              end=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(min(ends))) if ends else None,
                              endExact=bool(ends))
            o["pct"] = buy.get("discount_pct") or 0
            out.append(o)
    return out


# ---------------------------------------------------------------- API anahtarını Windows ile şifreleme (DPAPI)

class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(fn, raw):
    buf = ctypes.create_string_buffer(raw, len(raw))
    src, dst = _Blob(len(raw), buf), _Blob()
    if not getattr(ctypes.windll.crypt32, fn)(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
        raise OSError("Windows şifrelemesi başarısız")
    try:
        return ctypes.string_at(dst.data, dst.size)
    finally:
        ctypes.windll.kernel32.LocalFree(dst.data)


def seal(text):
    return base64.b64encode(_dpapi("CryptProtectData", text.encode())).decode()


def unseal(text):
    return _dpapi("CryptUnprotectData", base64.b64decode(text)).decode()
