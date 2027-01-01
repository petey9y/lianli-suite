#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 0. Stop/disable conflicting daemons (lianli-linux / coolercontrol-liqctld) if present
echo "==> Checking for conflicting USB daemons..."
systemctl --user disable --now lianli-daemon.service lianli-session.service 2>/dev/null || true
sudo systemctl disable --now coolercontrol-liqctld.service 2>/dev/null || true

echo "==> Installing Lian Li Suite for Linux from: $SCRIPT_DIR"

# 1. Install Python dependencies across Arch/CachyOS, Debian/Ubuntu, or Fedora
if command -v pacman >/dev/null 2>&1; then
    echo "==> Detected Arch / CachyOS (pacman)..."
    _FFMPEG=""; command -v ffmpeg >/dev/null 2>&1 || _FFMPEG="ffmpeg"
    sudo pacman -S --needed --noconfirm python-pyqt6 python-pyusb python-pycryptodome python-pillow python-dasbus $_FFMPEG
elif command -v apt-get >/dev/null 2>&1; then
    echo "==> Detected Debian / Ubuntu (apt)..."
    sudo apt-get update
    sudo apt-get install -y python3-pyqt6 python3-usb python3-crypto python3-pil python3-dasbus ffmpeg || \
        pip3 install --user PyQt6 pyusb pycryptodome Pillow dasbus
elif command -v dnf >/dev/null 2>&1; then
    echo "==> Detected Fedora (dnf)..."
    sudo dnf install -y python3-pyqt6 python3-pyusb python3-pycryptodomex python3-pillow python3-dasbus ffmpeg
else
    echo "==> Installing Python packages via pip..."
    pip3 install --user PyQt6 pyusb pycryptodome Pillow dasbus
fi

# 2. Install udev rules for direct USB/RF access (no root daemon required)
echo "==> Installing USB udev rules for Lian Li devices (1cbe:* & 1a86:*)..."
sudo tee /etc/udev/rules.d/99-lianli-suite.rules >/dev/null <<'UDEV'
SUBSYSTEM=="usb", ATTR{idVendor}=="1cbe", MODE="0666"
SUBSYSTEM=="usb", ATTR{idVendor}=="1a86", MODE="0666"
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1cbe", MODE="0666"
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1a86", MODE="0666"
KERNEL=="hidraw*", ENV{HID_ID}=="*00000DB0*|*00000B05*|*0000048D*|*000026CE*", MODE="0666"
SUBSYSTEM=="usb", ATTR{idVendor}=="0db0", MODE="0666"
UDEV
sudo udevadm control --reload-rules && sudo udevadm trigger


# 2b. Allow passwordless handoff between boot service and desktop GUI
echo "==> Installing polkit rule for seamless boot-to-GUI service handoff..."
sudo tee /etc/polkit-1/rules.d/50-lianli-suite.rules >/dev/null <<'POLKIT'
polkit.addRule(function(action, subject) {
    if (action.id == "org.freedesktop.systemd1.manage-units" &&
        action.lookup("unit") == "lianli-suite-boot.service" &&
        (subject.isInGroup("wheel") || subject.isInGroup("sudo"))) {
        return polkit.Result.YES;
    }
});
POLKIT

# 3. Install desktop launcher & './' RGB Fan icon
mkdir -p "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/256x256/apps"
cp -f "$SCRIPT_DIR/icon.png" "$HOME/.local/share/icons/hicolor/256x256/apps/lianli-standalone.png" 2>/dev/null || true
cat <<DESKTOP > "$HOME/.local/share/applications/lianli-standalone.desktop"
[Desktop Entry]
Type=Application
Name=Lian Li Suite for Linux
Comment=Direct USB/RF Fan, RGB & LCD Controller
Exec=/usr/bin/python3 $SCRIPT_DIR/main.py
Icon=$SCRIPT_DIR/icon.png
Terminal=false
Categories=Utility;Settings;
StartupWMClass=lianli-standalone
StartupNotify=false
DESKTOP
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "==> Installation complete! Launch 'Lian Li Suite for Linux' from your Applications menu or run:"
echo "    python3 $SCRIPT_DIR/main.py"
