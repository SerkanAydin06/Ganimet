"""Kendi kendini güncelleme: GitHub'daki son yayını indirir, doğrular ve kurar.

Çalışan bir exe kendi dosyalarını değiştiremez. Bu yüzden yeni sürüm ayrı klasöre açılır,
uygulama kapanır ve yeni exe (--apply) dosyaları yerine koyup uygulamayı yeniden başlatır.
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import app
import opener
import sources

REPO = "SerkanAydin06/Ganimet"
ASSET = "Ganimet-windows.zip"
INFO = "surum.json"        # paketle.py yazar: {version, sha256}
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
WORK = app.DATA / "update"
RETRY = 24 * 3600


def parse(version):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version or "")
    return tuple(map(int, m.groups())) if m else None


def newer(version):
    v = parse(version)
    return bool(v) and v > parse(app.VERSION)


def staged():
    """İndirilip doğrulanmış, kurulmayı bekleyen sürüm."""
    info = app.load("update/ready.json", {})
    if newer(info.get("version")) and (WORK / "new" / "Ganimet.exe").is_file():
        return info["version"]
    return None


def latest():
    """Son yayın: (sürüm, zip adresi, sha256). Yayın yoksa None."""
    try:        # yayınla gelen küçük dosya; GitHub'ın saatlik sorgu sınırına takılmaz
        info = sources.fetch(f"https://github.com/{REPO}/releases/latest/download/{INFO}", 0)
        version, digest = info["version"], info["sha256"]
        if parse(version) and re.fullmatch(r"[0-9a-f]{64}", digest):
            return version, f"{DOWNLOADS}v{version}/{ASSET}", digest
    except Exception as e:
        print("Sürüm dosyası okunamadı, GitHub'a soruluyor:", e, file=sys.stderr)
    try:
        rel = sources.fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 0)
    except urllib.error.HTTPError as e:
        if e.code == 404:       # yayın yok
            return None
        raise
    asset = next((a for a in rel["assets"] if a["name"] == ASSET), None)
    if not asset or not asset["browser_download_url"].startswith(DOWNLOADS):
        return None
    kind, _, digest = (asset.get("digest") or "").partition(":")
    if kind != "sha256" or not digest:
        raise RuntimeError("yayında sha256 özeti yok")
    return rel["tag_name"].lstrip("v"), asset["browser_download_url"], digest.lower()


def fetch():
    """Yeni sürüm varsa indirip hazırlar; hazır sürümün numarasını döndürür."""
    if staged():
        return staged()
    found = latest()
    if not found or not newer(found[0]):
        return None
    version, url, digest = found
    last = app.load("update.json", {})      # kurulamayan sürümü sürekli deneme
    if last.get("version") == version and time.time() - last.get("at", 0) < RETRY:
        raise RuntimeError(f"{version} kurulamadı, daha sonra yeniden denenecek")
    app.UPDATE["state"] = "downloading"
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    package, sha = WORK / ASSET, hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": sources.UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(package, "wb") as f:
        while chunk := r.read(1 << 16):
            sha.update(chunk)
            f.write(chunk)
    if sha.hexdigest() != digest:
        package.unlink()
        raise RuntimeError("indirilen dosya doğrulanamadı")
    with zipfile.ZipFile(package) as z:
        z.extractall(WORK / "new")
    package.unlink()
    app.save("update/ready.json", {"version": version})
    return staged()


def spawn(exe, *args):
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    with opener.detached():
        subprocess.Popen([str(exe), *args], cwd=app.DATA, env=env, close_fds=True,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)


def begin(hidden):
    """Kurulumu yeni exe'ye devreder. Çağıran hemen kapanmalı."""
    version = staged()
    app.save("update.json", {"version": version, "at": time.time()})
    (WORK / "ready.json").unlink()          # yarıda kalırsa her açılışta yeniden denenmesin
    spawn(WORK / "new" / "Ganimet.exe", "--apply", str(Path(sys.executable).parent), str(os.getpid()), *(["--hidden"] if hidden else []))


def patiently(fn, seconds=20):
    end = time.time() + seconds
    while True:
        try:
            return fn()
        except OSError:
            if time.time() > end:
                raise
            time.sleep(0.5)


def spare(target):
    """Yedek için boş bir ad. Önceki yedek kilitli kaldıysa sıradaki ad kullanılır, güncelleme ona takılmaz."""
    for i in range(100):
        backup = target.with_name(f"{target.name}.eski{i or ''}")
        shutil.rmtree(backup, ignore_errors=True)
        if not backup.exists():
            return backup
    raise OSError("eski sürümün yedekleri silinemiyor")


def apply(target, pid, hidden):
    """Yeni exe içinde çalışır: eski sürümü yedekler, yenisini koyar, olmazsa geri alır."""
    target, source = Path(target), Path(sys.executable).parent
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    proc = kernel.OpenProcess(0x00100000, False, int(pid))      # SYNCHRONIZE
    if proc:
        kernel.WaitForSingleObject(ctypes.c_void_p(proc), 30000)
        kernel.CloseHandle(ctypes.c_void_p(proc))
    try:
        backup = spare(target)
        patiently(lambda: target.rename(backup))
        try:
            shutil.copytree(source, target)
        except OSError:
            shutil.rmtree(target, ignore_errors=True)
            patiently(lambda: backup.rename(target))
            raise
        print(f"Güncellendi: {app.VERSION}")
    except OSError as e:
        print("Güncelleme kurulamadı, eski sürüm açılıyor:", e, file=sys.stderr)
    spawn(target / "Ganimet.exe", *(["--hidden"] if hidden else []))


def cleanup():
    """Başarılı açılıştan sonra yedeği ve indirme klasörünü siler."""
    if staged():
        return
    here = Path(sys.executable).parent
    for old in (*here.parent.glob(here.name + ".eski*"), WORK):
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)
