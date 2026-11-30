#Requires -Version 5.1
param(
  [switch]$ExplainOnly,
  [switch]$Yes,
  [ValidateSet("auto", "workstation", "balanced", "compact", "light")]
  [string]$Profile = "auto",
  [switch]$SkipModels,
  [switch]$SkipDiscord,
  [switch]$SkipSearch,
  [switch]$SkipOpenClaw,
  [switch]$SkipFileTasks,
  [switch]$SkipWhisper,
  [switch]$RegisterStartup
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Show-Doc([string]$Name) {
  $path = Join-Path $Root (Join-Path "docs" $Name)
  Write-Host ""
  Write-Host ("=" * 72)
  Get-Content -LiteralPath $path -Encoding UTF8 | ForEach-Object { Write-Host $_ }
}

Show-Doc "SCENARIOS.md"
Show-Doc "EXPANSION.md"
Show-Doc "NEXT_STEP.md"

if ($ExplainOnly) { exit 0 }

if (-not $Yes) {
  $answer = Read-Host "자원 확인과 구성을 계속하면 Y를 입력하세요"
  if ($answer -notmatch "^(y|Y)$") {
    Write-Host "구성을 중단했습니다."
    exit 0
  }
}

function Find-Python {
  if (Get-Command py -ErrorAction SilentlyContinue) { return "py" }
  if (Get-Command python -ErrorAction SilentlyContinue) { return "python" }
  return $null
}

$launcher = Find-Python
if (-not $launcher) {
  Write-Host "Python 3.11 이상이 필요합니다. 설치 후 이 스크립트를 다시 실행하세요."
  exit 1
}

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  if ($launcher -eq "py") { & py -3 -m venv (Join-Path $Root ".venv") }
  else { & python -m venv (Join-Path $Root ".venv") }
}
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $Root "requirements.txt")

& $venvPython -m personal_env configure --profile $Profile
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$activePath = Join-Path $Root "config\active.json"
$active = Get-Content -LiteralPath $activePath -Encoding UTF8 -Raw | ConvertFrom-Json

if (-not $SkipModels) {
  if (Get-Command ollama -ErrorAction SilentlyContinue) {
    foreach ($modelName in @($active.pull)) {
      Write-Host "ollama pull $modelName"
      & ollama pull $modelName
    }
  } else {
    Write-Host "Ollama가 없습니다. https://ollama.com/download 에서 설치한 뒤 setup.ps1을 다시 실행하세요."
  }
}

if (-not $SkipWhisper) {
  $device = [string]$active.whisper.device
  $requirements = Join-Path $Root "whisper\requirements.txt"
  if ($device -eq "cpu") { $requirements = Join-Path $Root "whisper\requirements-cpu.txt" }
  Write-Host "whisper dependencies: $requirements"
  & $venvPython -m pip install -r $requirements
  $whisperRoot = $env:WHISPER_ROOT
  if (-not $whisperRoot) {
    if (Test-Path "C:\Whisper") { $whisperRoot = "C:\Whisper" }
    else { $whisperRoot = Join-Path $env:USERPROFILE "Whisper" }
  }
  foreach ($folder in @("input", "output", "cache", "logs")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $whisperRoot $folder) | Out-Null
  }
  Write-Host "Whisper root: $whisperRoot"
  Write-Host "Whisper model: $($active.whisper.model) $($active.whisper.device) $($active.whisper.compute_type)"
}

if (-not $SkipSearch) {
  if (Get-Command docker -ErrorAction SilentlyContinue) {
    & docker compose -f (Join-Path $Root "docker\searxng\docker-compose.yml") up -d
  } else {
    Write-Host "Docker가 없어 SearXNG는 건너뜁니다. Vane이 3000 포트에 있으면 검색은 Vane을 사용합니다."
  }
}

if (-not $SkipOpenClaw) {
  if (Get-Command ollama -ErrorAction SilentlyContinue) {
    $openclawModel = [string]$active.models.openclaw
    Write-Host "ollama launch openclaw --model $openclawModel --yes"
    & ollama launch openclaw --model $openclawModel --yes
  }
}

if (-not $SkipFileTasks) {
  & $venvPython -m personal_env file init
}

if (-not $SkipDiscord) {
  & $venvPython -m personal_env service discord-init
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Discord 채널 생성은 토큰과 길드 ID가 있을 때 완료됩니다."
  }
}

if ($RegisterStartup) {
  $start = Join-Path $Root "scripts\start-all.ps1"
  $taskName = "PersonalEnv"
  schtasks /Create /TN $taskName /SC ONLOGON /RL LIMITED /F /TR "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$start`""
}

Write-Host ""
Write-Host "구성이 기록되었습니다: config\active.json"
Write-Host "Discord를 쓰려면 .env의 DISCORD_TOKEN과 DISCORD_ALLOWED_USER_IDS를 채운 뒤 scripts\start-all.ps1을 실행하세요."
Write-Host "전사는 whisper\Whisper.bat 입니다."
Write-Host "설정 대시보드는 python -m personal_env service dashboard 후 http://127.0.0.1:8787 입니다."
Write-Host "종합 설명서는 docs\MANUAL.md 입니다."
