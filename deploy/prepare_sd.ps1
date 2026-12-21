# prepare_sd.ps1 - Run on Windows laptop after flashing Raspberry Pi OS Lite
# This script configures the boot partition and packages the project.
#
# Usage (run as Administrator in PowerShell):
#   Set-ExecutionPolicy Bypass -Scope Process
#   cd C:\Users\Collen\pipboy-os\deploy
#   .\prepare_sd.ps1

param(
    [string]$SdDrive  = "",          # e.g. "E:" - auto-detected if blank
    [string]$WiFiSSID = "",          # your WiFi network name
    [string]$WiFiPass = "",          # your WiFi password
    [string]$WiFiCountry = "US",     # ISO 3166 country code
    [string]$PiHostname = "pipboy"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent

# ── Find SD card boot partition ─────────────────────────────────────────
function Find-SdDrive {
    $candidates = Get-Volume | Where-Object {
        $_.FileSystem -eq "FAT32" -and
        $_.DriveType -eq "Removable" -and
        $_.Size -lt 2GB   # boot partition is ~256MB
    }
    if ($candidates.Count -eq 1) {
        return ($candidates[0].DriveLetter + ":")
    }
    return $null
}

if (-not $SdDrive) {
    $SdDrive = Find-SdDrive
    if (-not $SdDrive) {
        Write-Host ""
        Write-Host "  Could not auto-detect SD card boot partition." -ForegroundColor Yellow
        Write-Host "  Available removable FAT32 volumes:"
        Get-Volume | Where-Object { $_.FileSystem -eq "FAT32" } |
            Format-Table DriveLetter, FileSystemLabel, Size, DriveType -AutoSize
        $SdDrive = Read-Host "  Enter drive letter (e.g. E)"
        if ($SdDrive -notmatch ":$") { $SdDrive += ":" }
    }
}

if (-not (Test-Path $SdDrive)) {
    Write-Error "Drive $SdDrive not found."
    exit 1
}
Write-Host ""
Write-Host "  SD boot partition: $SdDrive" -ForegroundColor Green

# ── WiFi credentials ───────────────────────────────────────────────────
if (-not $WiFiSSID) { $WiFiSSID = Read-Host "  WiFi SSID (network name)" }
if (-not $WiFiPass) {
    $securePwd = Read-Host "  WiFi Password" -AsSecureString
    $WiFiPass  = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
                    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePwd))
}

# ── Step 1: Enable SSH ─────────────────────────────────────────────────
Write-Host ""
Write-Host "[1/5] Enabling SSH..." -ForegroundColor Cyan
New-Item -ItemType File -Path "$SdDrive\ssh" -Force | Out-Null
Write-Host "      Created $SdDrive\ssh"

# ── Step 2: WiFi config ────────────────────────────────────────────────
Write-Host "[2/5] Writing WiFi config..." -ForegroundColor Cyan
$wpa = @"
country=$WiFiCountry
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1

network={
    ssid="$WiFiSSID"
    psk="$WiFiPass"
    key_mgmt=WPA-PSK
}
"@
$wpa | Out-File -FilePath "$SdDrive\wpa_supplicant.conf" -Encoding utf8 -NoNewline
Write-Host "      Created $SdDrive\wpa_supplicant.conf"

# ── Step 3: Hostname ───────────────────────────────────────────────────
Write-Host "[3/5] Setting hostname to '$PiHostname'..." -ForegroundColor Cyan
# Raspberry Pi Imager userconf method for newer OS versions
$userconf = "pi:`$6`$rBoByrWRKMY1EHFy`$x9ADX5aBjdCal0YRHi6pi1g7LlSMKmk4yFJPmkFrPJpOdQnN.Ku2dUYBhFMOi8klV0gNnD6MbOjIOL3n4Ot/1"
$userconf | Out-File -FilePath "$SdDrive\userconf.txt" -Encoding ascii -NoNewline
# Also set hostname via cmdline approach
$cmdline = Get-Content "$SdDrive\cmdline.txt" -Raw -ErrorAction SilentlyContinue
if ($cmdline -and $cmdline -notmatch "systemd.hostname") {
    $cmdline = $cmdline.TrimEnd() + " systemd.hostname=$PiHostname"
    $cmdline | Out-File -FilePath "$SdDrive\cmdline.txt" -Encoding ascii -NoNewline
}

# ── Step 4: Copy firstboot scripts ────────────────────────────────────
Write-Host "[4/5] Copying firstboot scripts..." -ForegroundColor Cyan
Copy-Item "$PSScriptRoot\firstboot.sh"             "$SdDrive\firstboot.sh" -Force
Copy-Item "$PSScriptRoot\pipboy-firstboot.service" "$SdDrive\pipboy-firstboot.service" -Force

# Make a small userconf script that installs the firstboot service
$firstbootEnable = @'
#!/bin/bash
# Called by Pi on first boot - installs and enables the firstboot service
chmod +x /boot/firstboot.sh
cp /boot/pipboy-firstboot.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable pipboy-firstboot.service
'@
$firstbootEnable | Out-File -FilePath "$SdDrive\enable-firstboot.sh" -Encoding ascii -NoNewline

# Append to /boot/firstrun.sh if Raspberry Pi Imager created it
$firstrun = "$SdDrive\firstrun.sh"
if (Test-Path $firstrun) {
    "`nbash /boot/enable-firstboot.sh" | Out-File -FilePath $firstrun -Encoding ascii -Append
    Write-Host "      Appended to existing firstrun.sh"
} else {
    # Create our own firstrun.sh
    $firstrunContent = @'
#!/bin/bash
bash /boot/enable-firstboot.sh
'@
    $firstrunContent | Out-File -FilePath $firstrun -Encoding ascii -NoNewline
    # Wire it into cmdline.txt
    $cmdline = Get-Content "$SdDrive\cmdline.txt" -Raw -ErrorAction SilentlyContinue
    if ($cmdline -and $cmdline -notmatch "firstrun.sh") {
        $cmdline = $cmdline.TrimEnd() + " systemd.run=/boot/firstrun.sh systemd.run_success_action=reboot"
        $cmdline | Out-File -FilePath "$SdDrive\cmdline.txt" -Encoding ascii -NoNewline
        Write-Host "      Wired firstrun.sh into cmdline.txt"
    }
}

# ── Step 5: Build and copy pipboy-os.zip ──────────────────────────────
Write-Host "[5/5] Packaging pipboy-os.zip..." -ForegroundColor Cyan
$zipPath = "$env:TEMP\pipboy-os.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }

# Exclude unnecessary files
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open($zipPath, 'Create')

$exclude = @('.venv', '__pycache__', '.pytest_cache', '*.pyc', 'deploy', '.git')

function Add-ToZip($zip, $dir, $baseName) {
    Get-ChildItem -Path $dir -Recurse -File | ForEach-Object {
        $relative = $_.FullName.Substring($dir.Length + 1)
        # Skip excluded patterns
        foreach ($ex in $exclude) {
            if ($relative -like "*$ex*") { return }
        }
        $entryName = "$baseName\$relative"
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
            $zip, $_.FullName, $entryName, 'Optimal') | Out-Null
    }
}

Add-ToZip $zip $ProjectRoot "pipboy-os"
$zip.Dispose()

$zipSize = (Get-Item $zipPath).Length / 1MB
Write-Host "      Built pipboy-os.zip ($([math]::Round($zipSize,1)) MB)"

Copy-Item $zipPath "$SdDrive\pipboy-os.zip" -Force
Write-Host "      Copied to $SdDrive\pipboy-os.zip"

# ── Summary ────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "  =============================================" -ForegroundColor Green
Write-Host "   SD CARD READY" -ForegroundColor Green
Write-Host "  =============================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Files on $SdDrive :"
Write-Host "    ssh                      - SSH enabled"
Write-Host "    wpa_supplicant.conf      - WiFi: $WiFiSSID"
Write-Host "    firstboot.sh             - Auto-installer"
Write-Host "    pipboy-os.zip            - Project files"
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor Yellow
Write-Host "    1. Eject the SD card safely"
Write-Host "    2. Insert into Raspberry Pi Zero 2 W"
Write-Host "    3. Power on - Pi will:"
Write-Host "       a. Connect to $WiFiSSID"
Write-Host "       b. Run firstboot.sh (installs all deps ~5-10 min)"
Write-Host "       c. Reboot and auto-start Pip-Boy OS"
Write-Host ""
Write-Host ("  Find Pi IP: ping " + $PiHostname + ".local")
Write-Host ("  SSH:        ssh pi@" + $PiHostname + ".local")
Write-Host ("  Web UI:     http://" + $PiHostname + ".local:5000")
Write-Host ""
