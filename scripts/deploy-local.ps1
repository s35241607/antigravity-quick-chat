<#
.SYNOPSIS
  Sync this repo into the installed Antigravity plugin and restart the Quick Chat sidecar.

.DESCRIPTION
  1. robocopy the repo into %USERPROFILE%\.gemini\config\plugins\quick-chat (fails on exit code >= 8)
  2. remove stale __pycache__ folders in the installed sidecar (outside .venv)
  3. stop only this plugin's sidecar: the pythonw launcher inside the plugin's .venv and its child
     (Antigravity's sidecar manager restarts it within a few seconds)
  4. wait up to -TimeoutSeconds for the new boot in quick-chat.log: "webview started" and the
     toggle and translate hotkeys registered (the switch hotkey is optional: its status is only
     reported). Prints the new log lines and exits 1 if the boot is not confirmed.

  Build the UI first (pnpm build in sidecars\quick-chat\ui_src): this script copies ui\index.html
  as it is on disk.

.EXAMPLE
  .\scripts\deploy-local.ps1
.EXAMPLE
  .\scripts\deploy-local.ps1 -NoRestart
#>
[CmdletBinding()]
param(
    [switch]$NoRestart,
    [int]$TimeoutSeconds = 20
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$dest = Join-Path $env:USERPROFILE '.gemini\config\plugins\quick-chat'
$sidecar = Join-Path $dest 'sidecars\quick-chat'
$log = Join-Path $env:USERPROFILE '.gemini\antigravity\sidecar_data\quick-chat\quick-chat\data\quick-chat.log'

if (-not (Test-Path (Join-Path $repo 'plugin.json'))) { throw "Not the repo root: $repo" }
if (-not (Test-Path $dest)) { throw "Plugin is not installed at $dest (run install.ps1 first)" }

Write-Host "Syncing $repo -> $dest"
& robocopy $repo $dest /E /NFL /NDL /NJH /NP `
    /XD .venv node_modules __pycache__ .git .claude .pytest_cache `
    /XF *.log *.tmp | Out-Null
$rc = $LASTEXITCODE
if ($rc -ge 8) { throw "robocopy failed with exit code $rc" }
Write-Host "  robocopy exit code $rc (0-7 = success)"

Get-ChildItem $sidecar -Directory -Recurse -Filter __pycache__ -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike "*\.venv\*" } |
    ForEach-Object { Remove-Item -Recurse -Force $_.FullName }

if ($NoRestart) {
    Write-Host 'Synced. Restart skipped (-NoRestart).'
    exit 0
}

# Read only what the new process writes. If the log rotates meanwhile, read it whole.
$offset = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }

$all = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'"
$launchers = @($all | Where-Object {
    $_.ExecutablePath -and $_.ExecutablePath.StartsWith($sidecar, [StringComparison]::OrdinalIgnoreCase) -and
    $_.CommandLine -like '*app.py*'
})
$launcherIds = @($launchers | ForEach-Object { $_.ProcessId })
$children = @($all | Where-Object { $launcherIds -contains $_.ParentProcessId })
$targets = @($children) + @($launchers)
if ($targets.Count -eq 0) {
    Write-Host 'No running Quick Chat sidecar found; Antigravity will start it when needed.'
} else {
    foreach ($p in $targets) {
        Write-Host "  stopping pythonw PID $($p.ProcessId)"
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$fresh = ''
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
    if (-not (Test-Path $log)) { continue }
    $len = (Get-Item $log).Length
    $start = if ($len -lt $offset) { 0 } else { $offset }
    $fs = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite')
    try {
        [void]$fs.Seek($start, 'Begin')
        $fresh = (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd()
    } finally {
        $fs.Dispose()
    }
    if ($fresh -match 'webview started' -and
        $fresh -match "hotkey statuses: \{'toggle': \(True, None\), 'translate': \(True, None\)") {
        $started = ($fresh -split "`n" | Select-String 'webview started' | Select-Object -First 1).Line.Trim()
        Write-Host "Restarted OK: $started"
        Write-Host '  hotkeys: toggle and translate registered'
        # The switch hotkey may be turned off ("") or taken by another program.
        if ($fresh -match "'switch': \(True, None\)") {
            Write-Host '  switch hotkey registered'
        } elseif ($fresh -match "'switch': \((False, [^)]*)\)") {
            Write-Host "  switch hotkey not registered: ($($Matches[1]))"
        }
        exit 0
    }
}

Write-Warning "Boot not confirmed within $TimeoutSeconds s. New log lines:"
if ($fresh) { $fresh -split "`n" | Select-Object -Last 30 | ForEach-Object { Write-Host "  $_" } }
else { Write-Host '  (nothing written yet)' }
exit 1
