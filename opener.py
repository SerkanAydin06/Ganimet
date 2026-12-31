"""Mağaza sayfalarını tarayıcı yerine mağazanın kendi uygulamasında açar; uygulama yoksa tarayıcıda."""
import contextlib
import ctypes
import os
import re
import threading
import urllib.error
import urllib.request
import webbrowser
import winreg
from urllib.parse import urljoin

import sources

GO_BETWEEN = re.compile(r"https://www\.gamerpower\.com/open/[\w-]+/?")
# Adres parçaları kalıptan geçmeden uygulamaya verilmez; dışarıdan gelen metin komuta karışamaz.
APPS = (
    ("Steam", "steam", re.compile(r"https://store\.steampowered\.com/account/registerkey/?"), lambda m: "steam://open/activateproduct"),
    ("Steam", "steam", re.compile(r"https://store\.steampowered\.com/(app|sub|bundle)/(\d+)(?:[/?#].*)?"),
     lambda m: f"steam://openurl/https://store.steampowered.com/{m[1]}/{m[2]}/"),
    ("Epic Games", "com.epicgames.launcher", re.compile(r"https://store\.epicgames\.com/(?:[a-z]{2}(?:-[A-Za-z]{2,4})?/)?p/([a-z0-9-]+)(?:[/?#].*)?"),
     lambda m: f"com.epicgames.launcher://store/p/{m[1]}"),
)


LAUNCH = threading.Lock()


@contextlib.contextmanager
def detached():
    """Açılan program Ganimet'in klasöründeki DLL'leri kullanmasın: Epic açık kaldıkça o dosyalar kilitleniyor, güncelleme takılıyordu."""
    kernel, old = ctypes.windll.kernel32, ctypes.create_unicode_buffer(32768)
    with LAUNCH:
        kernel.GetDllDirectoryW(len(old), old)
        kernel.SetDllDirectoryW(None)
        try:
            yield
        finally:
            kernel.SetDllDirectoryW(old.value or None)


def browse(url):
    with detached():
        webbrowser.open(url)


def installed(scheme):
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme + r"\shell\open\command") as k:
            m = re.match(r'"([^"]+)"|(\S+)', winreg.QueryValueEx(k, "")[0])
        return bool(m) and os.path.isfile(m[1] or m[2])
    except OSError:
        return False


class _Stop(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def resolve(url):
    """Aracı sitenin yönlendirdiği mağaza adresi; bulunamazsa adresin kendisi."""
    try:
        urllib.request.build_opener(_Stop).open(urllib.request.Request(url, headers={"User-Agent": sources.UA}), timeout=6).close()
    except urllib.error.HTTPError as e:
        target = urljoin(url, e.headers.get("Location") or "")
        return target if target.startswith("https://") else url
    except (OSError, ValueError):
        pass
    return url


def open_link(url, in_app=True):
    """Sayfayı açar; mağazanın uygulamasında açıldıysa onun adını, tarayıcıda açıldıysa None döndürür."""
    if in_app:
        target = resolve(url) if GO_BETWEEN.fullmatch(url) else url
        for name, scheme, pattern, address in APPS:
            m = pattern.fullmatch(target)
            if m and installed(scheme):
                try:
                    with detached():
                        os.startfile(address(m))
                    return name
                except OSError:
                    break
    browse(url)
    return None
