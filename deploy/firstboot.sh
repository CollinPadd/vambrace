#!/bin/bash
# Pip-Boy 3000 -- First-boot installer
# Runs once on first Pi boot, then disables itself.
# Triggered by pipboy-firstboot.service

set -e
LOG="/boot/pipboy-firstboot.log"
exec > >(tee -a "$LOG") 2>&1

echo "====================================="
echo " PIP-BOY 3000 FIRST-BOOT INSTALLER"
echo " $(date)"
echo "====================================="

PIUSER="${SUDO_USER:-$(logname 2>/dev/null || echo collinpadd)}"
PIPBOY_DIR="/home/$PIUSER/pipboy-os"
BOOT_ZIP="/boot/pipboy-os.zip"

echo "Installing for user: $PIUSER"
echo "Target directory:    $PIPBOY_DIR"

# -- 1. System packages ------------------------------------------------------
echo "[1/8] Installing system packages..."
apt-get update -q
apt-get install -y \
    python3 python3-pip python3-venv \
    libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev \
    libportaudio2 portaudio19-dev \
    mpg123 mpv alsa-utils libasound2-dev \
    sqlite3 git curl unzip \
    libopenjp2-7 libtiff5 \
    i2c-tools

# -- 2. Enable SPI for Waveshare display -------------------------------------
echo "[2/8] Enabling SPI..."
raspi-config nonint do_spi 0

# -- 3. Display overlay -------------------------------------------------------
echo "[3/8] Configuring Waveshare 3.5 display..."
CONFIG=/boot/firmware/config.txt
[ -f "$CONFIG" ] || CONFIG=/boot/config.txt
grep -q "dtoverlay=waveshare35a"   $CONFIG || echo "dtoverlay=waveshare35a,rotate=90" >> $CONFIG
grep -q "dtparam=i2s=on"           $CONFIG || echo "dtparam=i2s=on"                   >> $CONFIG
grep -q "dtoverlay=hifiberry-dac"  $CONFIG || echo "dtoverlay=hifiberry-dac"           >> $CONFIG
grep -q "hdmi_force_hotplug"       $CONFIG || echo "hdmi_force_hotplug=1"              >> $CONFIG

# -- 4. ALSA config for MAX98357A I2S amp ------------------------------------
echo "[4/8] Configuring I2S audio..."
cat > /etc/asound.conf << 'ALSA_EOF'
pcm.!default { type hw; card 0 }
ctl.!default { type hw; card 0 }
ALSA_EOF

# -- 5. Extract project from /boot/pipboy-os.zip -----------------------------
echo "[5/8] Extracting Pip-Boy OS..."
if [ -f "$BOOT_ZIP" ]; then
    mkdir -p "/home/$PIUSER"
    unzip -o "$BOOT_ZIP" -d "/home/$PIUSER/"
    chown -R "$PIUSER:$PIUSER" "$PIPBOY_DIR"
    echo "Extracted to $PIPBOY_DIR"
else
    echo "ERROR: $BOOT_ZIP not found on SD card."
    exit 1
fi

# -- 6. Python virtual environment -------------------------------------------
echo "[6/8] Setting up Python venv..."
sudo -u "$PIUSER" python3 -m venv "$PIPBOY_DIR/.venv"
sudo -u "$PIUSER" "$PIPBOY_DIR/.venv/bin/pip" install --upgrade pip
sudo -u "$PIUSER" "$PIPBOY_DIR/.venv/bin/pip" install -r "$PIPBOY_DIR/requirements.txt"

# -- 7. Database directory ---------------------------------------------------
echo "[7/8] Creating database directory..."
sudo -u "$PIUSER" mkdir -p "/home/$PIUSER/.pipboy"

# -- 8. Install systemd service ----------------------------------------------
echo "[8/8] Installing pipboy.service..."
cat > /etc/systemd/system/pipboy.service << SVCEOF
[Unit]
Description=Pip-Boy 3000 OS
After=network.target sound.target
Wants=network.target

[Service]
Type=simple
User=$PIUSER
WorkingDirectory=$PIPBOY_DIR
Environment=MOCK_GPIO=0
Environment=SDL_FBDEV=/dev/fb1
Environment=SDL_VIDEODRIVER=fbcon
Environment=SDL_NOMOUSE=1
ExecStart=$PIPBOY_DIR/.venv/bin/python3 src/main.py
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl daemon-reload
systemctl enable pipboy.service

# Permissions
usermod -aG audio,gpio,spi,i2c,video "$PIUSER"
chmod 666 /dev/fb1 2>/dev/null || true

# -- Disable this service ----------------------------------------------------
systemctl disable pipboy-firstboot.service
rm -f /etc/systemd/system/pipboy-firstboot.service
systemctl daemon-reload

echo ""
echo "====================================="
echo " INSTALLATION COMPLETE"
echo " Rebooting in 10 seconds..."
echo "====================================="
sleep 10
reboot
