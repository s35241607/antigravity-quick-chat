<#
.SYNOPSIS
  Sync this repo's app\ into the installed Flit, restart it and confirm it booted.

.DESCRIPTION
  1. robocopy app\ into %LOCALAPPDATA%\Programs\Flit\app (/MIR; keeps .venv; skips ui_src and tests)
  2. uv pip install -r requirements.txt into the installed venv (a no-op when nothing changed)
  3. remove stale __pycache__ folders in the installed app (outside .venv)
  4. stop Flit (launcher first, then the app and the interpreters uv's trampoline started)
     and start the launcher again, hidden
  5. wait up to -TimeoutSeconds for the new boot in %LOCALAPPDATA%\Flit\flit.log:
     "webview started" and the toggle and translate hotkeys registered (the switch hotkey
     is optional: its status is only reported). Prints the new log lines and exits 1 if
     the boot is not confirmed.

  Build the UI first (pnpm build in app\ui_src): this copies ui\index.html as it is on disk.
  Run install.ps1 once before the first deploy.

  Run it from a real terminal: a sandboxed or packaged agent host may redirect writes
  under %LOCALAPPDATA% to its own private copy, which the installed Flit never sees.

.EXAMPLE
  .\scripts\deploy-local.ps1
.EXAMPLE
  .\scripts\deploy-local.ps1 -NoRestart
#>
[CmdletBinding()]
param(
    [switch]$NoRestart,
    [int]$TimeoutSeconds = 25,
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\Flit')
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repo 'app'
$dest = Join-Path $InstallDir 'app'
$python = Join-Path $dest '.venv\Scripts\python.exe'
$pythonw = Join-Path $dest '.venv\Scripts\pythonw.exe'
$launcher = Join-Path $dest 'launcher.py'
$log = Join-Path $env:LOCALAPPDATA 'Flit\flit.log'

if (-not (Test-Path (Join-Path $source 'launcher.py'))) { throw "Not the repo root: $repo" }
if (-not (Test-Path $python)) { throw "Flit is not installed at $InstallDir (run install.ps1 first)" }

Write-Host "Syncing $source -> $dest"
& robocopy $source $dest /MIR /NFL /NDL /NJH /NJS /NP `
    /XD .venv ui_src tests __pycache__ node_modules .pytest_cache `
    /XF *.log *.tmp *.pyc | Out-Null
$rc = $LASTEXITCODE
if ($rc -ge 8) { throw "robocopy failed with exit code $rc" }
Write-Host "  robocopy exit code $rc (0-7 = success)"
Copy-Item (Join-Path $repo 'uninstall.ps1') $InstallDir -Force

uv pip install --python $python --quiet -r (Join-Path $dest 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'uv pip install failed' }

Get-ChildItem $dest -Directory -Recurse -Filter __pycache__ -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike "*\.venv\*" } |
    ForEach-Object { Remove-Item -Recurse -Force $_.FullName }

if ($NoRestart) {
    Write-Host 'Synced. Restart skipped (-NoRestart).'
    exit 0
}

# Read only what the new process writes. If the log rotates meanwhile, read it whole.
$offset = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }

$all = @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'")
$hit = @($all | Where-Object {
    ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($InstallDir, [StringComparison]::OrdinalIgnoreCase)) -or
    ($_.CommandLine -and $_.CommandLine.IndexOf($InstallDir, [StringComparison]::OrdinalIgnoreCase) -ge 0)
})
$ids = @($hit | ForEach-Object { $_.ProcessId })
$hit += @($all | Where-Object { ($ids -contains $_.ParentProcessId) -and ($ids -notcontains $_.ProcessId) })
foreach ($p in @($hit | Sort-Object { if ($_.CommandLine -like '*launcher.py*') { 0 } else { 1 } })) {
    Write-Host "  stopping $($p.Name) PID $($p.ProcessId)"
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 500
Start-Process -FilePath $pythonw -ArgumentList "`"$launcher`"" -WorkingDirectory $dest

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
