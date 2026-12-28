@echo off
rem dist klasorune Ganimet.exe ve Ganimet-Kurulum.exe uretir.
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt || exit /b 1
.venv\Scripts\python -X utf8 paketle.py
