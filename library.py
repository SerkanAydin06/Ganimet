"""Bu bilgisayardaki oyun kayıtları. Yalnızca okur; hesap bilgisi istemez, bir yere göndermez."""
import json
import os
import re
import winreg
from pathlib import Path
from urllib.parse import quote

EPIC = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Epic/EpicGamesLauncher/Data/Manifests"
EPIC_LIBRARY = Path(os.environ.get("LOCALAPPDATA", "")) / "com.epicgames.eglv2/cache/prod/account"


def epic_titles(folder=EPIC):
    titles = []
    for f in folder.glob("*.item"):
        try:
            game = json.loads(f.read_text("utf-8-sig"))
            main = game.get("MainGameAppName") or game["AppName"]
            if game.get("bIsApplication", True) and main == game["AppName"]:      # ek paketleri atla
                titles.append(game["DisplayName"])
        except (OSError, ValueError, KeyError):
            continue
    return titles


def _read(path):
    try:
        return json.loads(path.read_text("utf-8-sig"))
    except (OSError, ValueError):
        return None


def epic_library(folder=EPIC_LIBRARY):
    """Epic Games Launcher'da açık hesabın kütüphanesi: [{title, img, dlc, mins, play}]; kayıt yoksa None.
    Giriş anahtarlarının durduğu klasöre bakılmaz."""
    try:
        files = [(f.stat().st_mtime, f) for f in folder.glob("*/library-cache.json")]
        if not files:
            return None
        file = max(files)[1]        # birden çok hesap girdiyse en son kullanılan
        items = _read(file)["items"]
    except (OSError, KeyError, TypeError):
        return None
    if not isinstance(items, list):
        return None
    try:
        times = {t["artifactId"]: t["totalTime"] for t in _read(file.with_name("playtime-cache.json"))["items"]}
    except (KeyError, TypeError):
        times = {}
    catalog = _read(folder.parent / "catalog-cache.json")
    catalog = catalog.get("items") if isinstance(catalog, dict) else None
    out = {}
    for i in items:
        try:
            if not i.get("owned", True) or not isinstance(i["title"], str) or not i["title"]:
                continue
            app = i.get("appId") or {}
            seconds = times.get(app.get("appName"))
            row = {"title": i["title"], "img": "", "dlc": False, "mins": int(seconds // 60) if type(seconds) in (int, float) else 0}
            code = [app.get(k) for k in ("namespaceId", "itemId", "appName")]
            if all(isinstance(c, str) and re.fullmatch(r"[\w.-]+", c, re.A) for c in code):
                row["play"] = ":".join(code)        # launcher oyunu bu adla başlatıyor
        except (KeyError, AttributeError, TypeError):
            continue
        try:        # kapak ve ek paket bilgisi ayrı dosyada; olmasa da oyun listelenir
            info = catalog[app["itemId"]]["item"]
            row["dlc"] = bool(info.get("mainGameItem")) or "games" not in {c["path"] for c in info["categories"]}
            wide = [k for k in info["keyImages"] if k["type"] == "DieselGameBox" and k["url"].startswith("https://")]
            if wide:
                row["img"] = quote(max(wide, key=lambda k: k["width"])["url"], safe=":/%") + "?w=640&resize=1"
        except (KeyError, TypeError, AttributeError):
            pass
        out.setdefault(row["title"], row)
    return sorted(out.values(), key=lambda r: r["title"]) if out or not items else None


def steam_appids(folder=None):
    try:
        if folder is None:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                folder = winreg.QueryValueEx(k, "SteamPath")[0]
        text = (Path(folder) / "steamapps/libraryfolders.vdf").read_text("utf-8", "replace")
    except OSError:
        return []
    return [int(i) for block in re.findall(r'"apps"\s*\{([^}]*)\}', text) for i in re.findall(r'"(\d+)"\s+"\d+"', block)]
