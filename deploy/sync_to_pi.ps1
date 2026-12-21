# sync_to_pi.ps1 — Push project changes to Pi over SSH (after first boot)
# Faster than re-flashing for updates.
#
# Usage:
#   .\sync_to_pi.ps1                    # auto-find pipboy.local
#   .\sync_to_pi.ps1 -PiHost 192.168.1.50

param(
    [string]$PiHost    = "pipboy.local",
    [string]$PiUser    = "pi",
    [string]$RemoteDir = "/home/pi/pipboy-os"
)

$ProjectRoot = Split-Path $PSScriptRoot -Parent

Write-Host ""
Write-Host "  PIP-BOY OS — SYNC TO PI" -ForegroundColor Green
Write-Host "  Target: $PiUser@$PiHost:$RemoteDir"
Write-Host ""

# Check SSH is available
if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    Write-Error "ssh not found. Enable OpenSSH in Windows Features or install Git for Windows."
    exit 1
}

# Test connection
Write-Host "  Testing connection..." -ForegroundColor Cyan
$test = ssh -o "ConnectTimeout=5" -o "StrictHostKeyChecking=no" "$PiUser@$PiHost" "echo OK" 2>&1
if ($test -ne "OK") {
    Write-Error "Cannot reach $PiHost. Is the Pi on and connected to WiFi?"
    exit 1
}
Write-Host "  Connected." -ForegroundColor Green

# Check if rsync available (Git for Windows includes it)
if (Get-Command rsync -ErrorAction SilentlyContinue) {
    Write-Host "  Syncing with rsync..." -ForegroundColor Cyan
    rsync -avz --progress `
        --exclude='.venv' `
        --exclude='__pycache__' `
        --exclude='.pytest_cache' `
        --exclude='*.pyc' `
        --exclude='.git' `
        --exclude='deploy' `
        "$ProjectRoot/" `
        "${PiUser}@${PiHost}:${RemoteDir}/"
} else {
    # Fallback: zip and scp
    Write-Host "  rsync not found — using zip+scp fallback..." -ForegroundColor Yellow
    $zipPath = "$env:TEMP\pipboy-sync.zip"
    if (Test-Path $zipPath) { Remove-Item $zipPath }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [System.IO.Compression.ZipFile]::Open($zipPath, 'Create')
    $exclude = @('.venv','__pycache__','.pytest_cache','*.pyc','deploy','.git')
    Get-ChildItem -Path $ProjectRoot -Recurse -File | ForEach-Object {
        $rel = $_.FullName.Substring($ProjectRoot.Length + 1)
        foreach ($ex in $exclude) { if ($rel -like "*$ex*") { return } }
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, $rel, 'Optimal') | Out-Null
    }
    $zip.Dispose()

    $sz = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
    Write-Host "  Uploading $sz MB..." -ForegroundColor Cyan
    scp -o "StrictHostKeyChecking=no" $zipPath "${PiUser}@${PiHost}:/tmp/pipboy-sync.zip"
    ssh -o "StrictHostKeyChecking=no" "$PiUser@$PiHost" `
        "unzip -o /tmp/pipboy-sync.zip -d $RemoteDir && rm /tmp/pipboy-sync.zip && echo DONE"
}

# Restart service on Pi
Write-Host ""
Write-Host "  Restarting pipboy.service on Pi..." -ForegroundColor Cyan
ssh -o "StrictHostKeyChecking=no" "$PiUser@$PiHost" `
    "sudo systemctl restart pipboy.service && sudo systemctl status pipboy.service --no-pager -l"

Write-Host ""
Write-Host "  Sync complete." -ForegroundColor Green
Write-Host "  Web UI: http://${PiHost}:5000"
Write-Host ""
