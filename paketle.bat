@echo off
rem dist\Ganimet\Ganimet.exe uretir.
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --name Ganimet --icon icon.ico --version-file version.txt --add-data "web;web" --add-data "icon.ico;." desktop.py
