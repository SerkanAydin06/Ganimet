@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. python.org adresinden kurup tekrar dene.
  pause
  exit /b 1
)
start "" pythonw -X utf8 app.py
