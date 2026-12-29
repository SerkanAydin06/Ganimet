"""Bu bilgisayardaki oyun kayıtları. Yalnızca okur; hesap bilgisi istemez, bir yere göndermez."""
import json
import os
import re
import winreg
from pathlib import Path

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


def epic_library(folder=EPIC_LIBRARY):
    """Epic Games Launcher'da açık hesabın kütüphanesindeki adlar; kayıt yoksa None. Giriş anahtarlarının durduğu klasöre bakılmaz."""
    try:
        files = [(f.stat().st_mtime, f) for f in folder.glob("*/library-cache.json")]
        if not files:
            return None
        items = json.loads(max(files)[1].read_text("utf-8-sig"))["items"]      # birden çok hesap girdiyse en son kullanılan
        return sorted({i["title"] for i in items if i.get("owned", True) and isinstance(i.get("title"), str) and i["title"]})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def steam_appids(folder=None):
    try:
        if folder is None:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                folder = winreg.QueryValueEx(k, "SteamPath")[0]
        text = (Path(folder) / "steamapps/libraryfolders.vdf").read_text("utf-8", "replace")
    except OSError:
        return []
    return [int(i) for block in re.findall(r'"apps"\s*\{([^}]*)\}', text) for i in re.findall(r'"(\d+)"\s+"\d+"', block)]
