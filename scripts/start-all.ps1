$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "missing venv. Run installer/setup.ps1 first." }
Start-Process -FilePath $Python -ArgumentList "-m","personal_env","service","pc" -WorkingDirectory $Root
Start-Process -FilePath $Python -ArgumentList "-m","personal_env","service","desktop" -WorkingDirectory $Root
Start-Process -FilePath $Python -ArgumentList "-m","personal_env","service","discord" -WorkingDirectory $Root
Start-Process -FilePath $Python -ArgumentList "-m","personal_env","service","dashboard" -WorkingDirectory $Root
Write-Host "PC API, desktop API, Discord bot, and dashboard started in separate processes."
Write-Host "Dashboard: http://127.0.0.1:8787"
