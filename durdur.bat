@echo off
powershell -NoProfile -Command "try { Invoke-RestMethod -Method Post http://127.0.0.1:8787/api/quit | Out-Null; 'Ganimet kapatildi.' } catch { 'Ganimet zaten calismiyor.' }"
timeout /t 2 >nul
