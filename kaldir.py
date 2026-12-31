"""Ganimet'i kaldırır. Windows'un "Yüklü uygulamalar" listesindeki Kaldır düğmesi buraya gelir."""
import ctypes
import os
import subprocess
import sys
import time
import urllib.request
import winreg
from pathlib import Path

import app

UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Ganimet"
KEYS = (UNINSTALL, r"Software\Classes\ganimet\shell\open\command", r"Software\Classes\ganimet\shell\open", r"Software\Classes\ganimet\shell",
        r"Software\Classes\ganimet", rf"Software\Classes\AppUserModelId\{app.APP_ID}")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SHORTCUTS = r"""
foreach ($folder in 'Desktop', 'Programs') {
  $file = Join-Path ([Environment]::GetFolderPath($folder)) 'Ganimet.lnk'
  if ((Test-Path -LiteralPath $file) -and (New-Object -ComObject WScript.Shell).CreateShortcut($file).TargetPath -eq $env:GANIMET_EXE) { Remove-Item -LiteralPath $file -Force }
}
"""
# Çalışan exe kendini silemez: bu betik kapanmasını bekler. Klasörde yalnızca Ganimet'in kendi dosyaları silinir.
FILES = r"""
Wait-Process -Id $env:GANIMET_PID -Timeout 30 -ErrorAction SilentlyContinue
$paths = @((Join-Path $env:GANIMET_DIR 'Ganimet.exe'), (Join-Path $env:GANIMET_DIR '_internal'))
$paths += @(Get-ChildItem -LiteralPath (Split-Path $env:GANIMET_DIR) -Directory -Filter "$(Split-Path $env:GANIMET_DIR -Leaf).eski*" | ForEach-Object { $_.FullName })
if ($env:GANIMET_DATA) { $paths += $env:GANIMET_DATA }
foreach ($try in 1..100) {
  $left = @($paths | Where-Object { Test-Path -LiteralPath $_ })
  if (-not $left) { break }
  $left | ForEach-Object { Remove-Item -LiteralPath $_ -Recurse -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Milliseconds 500
}
if ((Test-Path -LiteralPath $env:GANIMET_DIR) -and -not (Get-ChildItem -LiteralPath $env:GANIMET_DIR -Force)) { Remove-Item -LiteralPath $env:GANIMET_DIR -Force }
"""


def register(exe):
    """Uygulamayı Windows'un "Yüklü uygulamalar" listesine yazar."""
    exe = Path(exe)
    values = {"DisplayName": "Ganimet", "DisplayVersion": app.VERSION, "Publisher": "Ganimet", "DisplayIcon": str(exe),
              "InstallLocation": str(exe.parent), "UninstallString": f'"{exe}" --kaldir', "QuietUninstallString": f'"{exe}" --kaldir --sessiz',
              "NoModify": 1, "NoRepair": 1}
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as k:
        for name, value in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ, value)


def unregister():
    for path in KEYS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, "Ganimet")
    except OSError:
        pass


def close_running():
    base = f"http://127.0.0.1:{app.PORT}/api/"
    try:
        urllib.request.urlopen(urllib.request.Request(base + "quit", b"", method="POST"), timeout=4).close()
        for _ in range(20):
            time.sleep(0.5)
            urllib.request.urlopen(base + "status", timeout=2).close()
    except OSError:
        pass


def powershell(script, **env):
    return subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env={**os.environ, **env},
                            cwd=os.environ.get("SystemRoot"), creationflags=0x08000000)


def delete_files(folder, pid, data=None):
    folder = Path(folder)
    if not (folder / "Ganimet.exe").is_file():
        raise RuntimeError("Ganimet klasörü bulunamadı")
    return powershell(FILES, GANIMET_DIR=str(folder), GANIMET_PID=str(pid), GANIMET_DATA=str(data or ""))


def main():
    quiet = "--sessiz" in sys.argv
    ask = lambda text, kind: ctypes.windll.user32.MessageBoxW(None, text, "Ganimet", kind | 0x40000)       # 0x40000: öne gelsin
    if not quiet and ask("Ganimet bu bilgisayardan kaldırılsın mı?", 0x24) != 6:
        return
    # varsayılan "Hayır": yanlışlıkla silinmesin
    wipe = not quiet and ask("İstek listen, hedef fiyatların ve aldıkların da silinsin mi?\n\nHayır dersen Ganimet’i yeniden kurduğunda listelerin geri gelir.", 0x124) == 6
    close_running()
    unregister()
    powershell(SHORTCUTS, GANIMET_EXE=sys.executable).wait(60)
    os.chdir(os.environ.get("SystemRoot", "C:\\"))
    if not quiet:
        ask("Ganimet kaldırıldı.", 0x40)
    delete_files(Path(sys.executable).parent, os.getpid(), app.DATA if wipe else None)
