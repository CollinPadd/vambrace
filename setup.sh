#!/bin/bash
# First-time Raspberry Pi Zero 2 W setup for Pip-Boy OS
set -e

echo "=== PIP-BOY OS SETUP ==="

# 1. System packages
sudo apt-get update -q
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev \
    libportaudio2 portaudio19-dev \
    mpg123 mpv \
    alsa-utils libasound2-dev \
    sqlite3 \
    git curl \
    libopenjp2-7 libtiff5 \
    i2c-tools

# 2. Enable SPI (for display)
sudo raspi-config nonint do_spi 0
echo "SPI enabled"

# 3. Enable I2S (for audio)
if ! grep -q "dtoverlay=hifiberry-dac" /boot/config.txt; then
    echo "dtoverlay=hifiberry-dac" | sudo tee -a /boot/config.txt
fi
if ! grep -q "dtparam=i2s=on" /boot/config.txt; then
    echo "dtparam=i2s=on" | sudo tee -a /boot/config.txt
fi

# 4. Configure Waveshare 3.5" display
if ! grep -q "dtoverlay=waveshare35a" /boot/config.txt; then
    echo "dtoverlay=waveshare35a,rotate=90" | sudo tee -a /boot/config.txt
    echo "hdmi_force_hotplug=1" | sudo tee -a /boot/config.txt
fi

# 5. Install Waveshare LCD driver
if [ ! -d "/tmp/LCD-show" ]; then
    git clone https://github.com/goodtft/LCD-show.git /tmp/LCD-show --depth 1
fi

# 6. Create virtual environment
VENV_DIR="$HOME/pipboy-os/.venv"
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

# 7. Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 8. Create database directory
mkdir -p "$HOME/.pipboy"

# 9. Install systemd service
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo cp "$SCRIPT_DIR/pipboy.service" /etc/systemd/system/
sudo sed -i "s|/home/pi/pipboy-os|$SCRIPT_DIR|g" /etc/systemd/system/pipboy.service
sudo sed -i "s|/usr/bin/python3|$VENV_DIR/bin/python3|g" /etc/systemd/system/pipboy.service
sudo systemctl daemon-reload
sudo systemctl enable pipboy.service
echo "systemd service installed and enabled"

# 10. ALSA audio config for MAX98357A I2S
cat > /tmp/asound.conf << 'EOF'
pcm.!default {
    type hw
    card 0
}
ctl.!default {
    type hw
    card 0
}
EOF
sudo cp /tmp/asound.conf /etc/asound.conf

# 11. Permissions
sudo usermod -aG audio,gpio,spi,i2c,video "$USER"
sudo chmod 666 /dev/fb1 2>/dev/null || true

echo ""
echo "=== SETUP COMPLETE ==="
echo "Reboot required: sudo reboot"
echo "After reboot, start with: sudo systemctl start pipboy"
echo "Or manually: MOCK_GPIO=0 python3 src/main.py"
