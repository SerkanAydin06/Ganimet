# Yalnızca GitHub'ın boş makinesinde çalışır: kurar, açıldığını görür, kaldırır. Kendi bilgisayarında çalıştırma.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Bu deneme yalnızca GitHub Actions içindir.' }
$folder = "$env:LOCALAPPDATA\Programs\Ganimet"
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Ganimet'
function Wait-Until($what, [scriptblock]$test) {
  foreach ($i in 1..60) { if (& $test) { "Tamam: $what"; return }; Start-Sleep 1 }
  Get-Content "$env:LOCALAPPDATA\Ganimet\log.txt" -ErrorAction SilentlyContinue
  throw "Olmadı: $what"
}
Start-Process dist\Ganimet-Kurulum.exe -ArgumentList '--sessiz' -Wait
Wait-Until 'uygulama açıldı' { try { (Invoke-RestMethod http://127.0.0.1:8787/api/status -TimeoutSec 3).version } catch { $false } }
Wait-Until 'yüklü uygulamalar listesinde' { Test-Path $key }
if (-not (Test-Path "$([Environment]::GetFolderPath('Desktop'))\Ganimet.lnk")) { throw 'Masaüstü kısayolu yok' }
Start-Process "$folder\Ganimet.exe" -ArgumentList '--kaldir', '--sessiz' -Wait
Wait-Until 'program klasörü silindi' { -not (Test-Path $folder) }
if ((Test-Path $key) -or (Test-Path "$([Environment]::GetFolderPath('Desktop'))\Ganimet.lnk")) { throw 'Kayıt ya da kısayol kaldı' }
if (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name Ganimet -ErrorAction SilentlyContinue) { throw 'Otomatik başlatma kaldı' }
if (-not (Test-Path "$env:LOCALAPPDATA\Ganimet")) { throw 'Sessiz kaldırma listeleri silmemeliydi' }
'Kurulum ve kaldırma çalışıyor.'
