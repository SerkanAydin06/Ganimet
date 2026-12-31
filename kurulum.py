"""Ganimet-Kurulum.exe: uygulamayı kullanıcı klasörüne kurar, yönetici izni istemez."""
import ctypes
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import winreg
import zipfile
from pathlib import Path

PACKAGE = Path(getattr(sys, "_MEIPASS", ".")) / "Ganimet-windows.zip"
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ganimet"
SHORTCUTS = r"""
$sh = New-Object -ComObject WScript.Shell
foreach ($folder in 'Desktop', 'Programs') {
  $s = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath($folder)) 'Ganimet.lnk'))
  $s.TargetPath = $env:GANIMET_EXE; $s.WorkingDirectory = Split-Path $env:GANIMET_EXE
  $s.Description = 'Bedava ve indirimli oyunlar'; $s.Save()
}
"""


def say(text, icon):
    ctypes.windll.user32.MessageBoxW(None, text, "Ganimet Kurulum", icon)


def patiently(fn, seconds=15):
    """Dosyaları o an kullanan biri (kapanan uygulama, virüs tarayıcı) varsa bekler."""
    end = time.time() + seconds
    while True:
        try:
            return fn()
        except OSError:
            if time.time() > end:
                raise
            time.sleep(0.5)


def spare(target):
    """Yedek için boş bir ad; önceki yedek kilitli kaldıysa sıradaki."""
    for i in range(100):
        old = target.with_name(f"{target.name}.eski{i or ''}")
        shutil.rmtree(old, ignore_errors=True)
        if not old.exists():
            return old
    raise OSError("eski sürümün yedekleri silinemiyor")


def swap(staging, target):
    """Yeni klasörü yerine koyar; olmazsa eskisini geri getirir."""
    old, had = spare(target), target.exists()
    if had:
        patiently(lambda: target.rename(old))
    try:
        patiently(lambda: staging.rename(target))
    except OSError:
        if had:
            patiently(lambda: old.rename(target))
        raise


def main():
    quiet = "--sessiz" in sys.argv
    try:        # açık Ganimet varsa kapat
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8787/api/quit", b"", method="POST"), timeout=4).close()
        time.sleep(3)
    except OSError:
        pass
    first = not TARGET.exists()
    staging = TARGET.with_name("Ganimet.yeni")
    shutil.rmtree(staging, ignore_errors=True)
    with zipfile.ZipFile(PACKAGE) as z:
        z.extractall(staging)
    swap(staging, TARGET)
    exe = TARGET / "Ganimet.exe"
    env = {**os.environ, "GANIMET_EXE": str(exe), "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUTS], env=env, creationflags=0x08000000, timeout=60, check=True)
    if first:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            winreg.SetValueEx(k, "Ganimet", 0, winreg.REG_SZ, f'"{exe}" --hidden')
    subprocess.Popen([str(exe)], cwd=TARGET.parent, env=env, close_fds=True)
    if not quiet:
        say("Ganimet kuruldu. Masaüstündeki simgeden açabilirsin.", 0x40)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        say(f"Kurulum tamamlanamadı: {e}", 0x10)
        sys.exit(1)
