"""dist/ içine uygulamayı, güncelleme paketini (zip) ve Ganimet-Kurulum.exe dosyasını üretir."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

import app

ROOT = Path(__file__).resolve().parent
BUILD, DIST = ROOT / "build", ROOT / "dist"


def version_file(name):
    nums = tuple(map(int, app.VERSION.split("."))) + (0,)
    path = BUILD / f"{name}.txt"
    path.write_text(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={nums}, prodvers={nums}), kids=[
StringFileInfo([StringTable('041F04B0', [StringStruct('FileDescription', '{name}'), StringStruct('ProductName', 'Ganimet'),
StringStruct('FileVersion', '{app.VERSION}'), StringStruct('ProductVersion', '{app.VERSION}')])]),
VarFileInfo([VarStruct('Translation', [0x041F, 1200])])])""", "utf-8")
    return str(path)


def build(script, name, *extra):
    PyInstaller.__main__.run(["--noconfirm", "--windowed", "--log-level", "WARN", "--name", name, "--icon", str(ROOT / "icon.ico"),
                              "--version-file", version_file(name), "--distpath", str(DIST), "--workpath", str(BUILD),
                              "--specpath", str(BUILD), *extra, str(ROOT / script)])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "v" + app.VERSION:
        sys.exit(f"Etiket {sys.argv[1]}, uygulama sürümü ise {app.VERSION}")
    BUILD.mkdir(exist_ok=True)
    build("desktop.py", "Ganimet", "--add-data", f"{ROOT / 'web'};web", "--add-data", f"{ROOT / 'icon.ico'};.")
    subprocess.run([str(DIST / "Ganimet" / "Ganimet.exe"), "--kontrol"], timeout=120, check=True)      # açılmayan paket yayınlanmasın
    package = shutil.make_archive(str(DIST / "Ganimet-windows"), "zip", DIST / "Ganimet")
    digest = hashlib.sha256(Path(package).read_bytes()).hexdigest()
    (DIST / "surum.json").write_text(json.dumps({"version": app.VERSION, "sha256": digest}), "utf-8")      # güncelleme denetimi bunu okur
    build("kurulum.py", "Ganimet-Kurulum", "--onefile", "--add-data", f"{package};.")
    print("Hazır:", app.VERSION, *(f"{p.name} {p.stat().st_size >> 20} MB" for p in DIST.glob("Ganimet-*")))
