<#
.SYNOPSIS
  一鍵安裝 Antigravity Quick Chat Plugin 到目前的 Windows 電腦。
.DESCRIPTION
  若從外部資料夾執行，會先同步檔案到 %USERPROFILE%\.gemini\config\plugins\quick-chat，
  再使用 uv 建立 Python 3.12 虛擬環境並安裝依賴（免安裝 Node.js / pnpm）。
#>
param(
  [switch]$LaunchNow
)

$ErrorActionPreference = "Stop"

$SourceRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetRoot = Join-Path $env:USERPROFILE ".gemini\config\plugins\quick-chat"

Write-Host "=== Antigravity Quick Chat Installer ===" -ForegroundColor Cyan

# 1. Check uv
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Error "找不到 uv，請先安裝：powershell -ExecutionPolicy ByPass -c `"irm https://astral.sh/uv/install.ps1 | iex`""
}

# 2. Check agy
if (-not (Get-Command agy -ErrorAction SilentlyContinue)) {
  Write-Warning "尚未偵測到 agy CLI，請確認已安裝 Antigravity CLI 並完成一次登入。"
} else {
  $ver = (agy --version 2>&1)
  Write-Host "已偵測到 agy CLI: $ver" -ForegroundColor Green
}

# 3. Copy plugin files if running outside target plugin folder
if ((Resolve-Path $SourceRoot).Path -ne $TargetRoot) {
  Write-Host "複製 Plugin 到 $TargetRoot ..." -ForegroundColor Yellow
  New-Item -ItemType Directory -Force -Path $TargetRoot | Out-Null
  robocopy $SourceRoot $TargetRoot /E /XD .venv node_modules __pycache__ .git /XF *.log *.tmp | Out-Null
  if ($LASTEXITCODE -ge 8) {
    Write-Error "複製檔案失敗 (robocopy exit code: $LASTEXITCODE)"
  }
}

# 4. Create Python venv & install dependencies
$SidecarDir = Join-Path $TargetRoot "sidecars\quick-chat"
Push-Location $SidecarDir
try {
  Write-Host "建立 Python 虛擬環境並安裝依賴..." -ForegroundColor Yellow
  uv venv .venv --python 3.12
  uv pip install --python .venv\Scripts\python.exe pywebview pystray pillow edge-tts anthropic
} finally {
  Pop-Location
}

Write-Host "`n安裝完成！" -ForegroundColor Green
Write-Host "1. 開啟 Antigravity App 即會自動常駐啟動（預設熱鍵：Alt+Space / 反白快選動作：Alt+E）。"
Write-Host "2. 或直接執行 $SidecarDir\launch.cmd 立即開啟視窗。"

if ($LaunchNow) {
  Start-Process -FilePath "$SidecarDir\.venv\Scripts\pythonw.exe" -ArgumentList "app.py --show" -WorkingDirectory $SidecarDir
}
