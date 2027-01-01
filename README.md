# Lian Li Suite for Linux (L-Connect 3 Alternative)

Native Linux USB & 2.4 GHz L-Wireless Fan Curve, Hardware RGB, and Dual LCD Controller for **Lian Li UNI FAN SL-Infinity Wireless**, **UNI FAN TL LCD Wireless**, and **HydroShift II LCD-S / LCD-C AIO** coolers.

**Author & Maintainer:** Gary C (`casper1922@proton.me`)

## Supported Hardware
- **L-Wireless 2.4 GHz Sync Controller** (`0416:8040` / `1a86:2107`) — RF Device Discovery, Bind / Unbind, Bind Lock (`0x12 0x15`), and Hardware PWM Curves
- **UNI FAN SL-Infinity Wireless** — 3-Zone (`Center` / `Inner` / `Outer`) Static RGB, Per-Fan Individual RGB (`Fan 1`–`Fan 11`), and Hardware-Native 24-Frame `7-bit` `tinyuz` Animations
- **UNI FAN TL / TL LCD Wireless** (`1cbe:0005` / `1cbe:0006`) — 400×400 LCD Telemetry Gauges, Custom Image/Video Uploads, 0°–270° Rotation, Multi-Fan Cloning & Rear Ring RGB
- **HydroShift II LCD-S / LCD-C AIO** (`1cbe:a021` / `1cbe:a034`) — 480×480 Circular/Square LCD Telemetry, Custom Themes, Wayland Desktop Screen Mirroring & Pump PWM Curves

## Key Features
- **Hardware-Native 24-Frame RGB Engine:** `Static (Custom Colors)`, `Cycle All Effects` (`15s`–`10m`), `Rainbow Wave`, `Soft Rainbow`, `Moody Rainbow`, `Rainbow Swirl`, `Spectrum Cycle`, `Color Breathing`, `Meteor Chase`, `Neon Pulse (Cyberpunk)`, and `Dual-Tone Shift` with live **Effect Speed**, **Effect Brightness**, **Sync All Racks**, and per-rack **Reverse Direction** toggles.
- **Per-Fan Individual RGB & Identify Fan:** Customize any individual fan across Center, Inner, and Outer zones or pulse any single fan blue to locate it inside your case.
- **Interactive CPU Temp / RPM Graph Curves:** Drag control points, add/remove nodes (`3`–`8` points), run hardware min/max RPM calibration, and toggle per-rack **RPM Boost (+5%)**.
- **Multi-Vendor Motherboard ARGB LED Strips (30+ FPS Direct HID):** Native USB HID support for **MSI Mystic Light**, **ASUS Aura USB**, **Gigabyte RGB Fusion 2.0**, and **ASRock Polychrome USB** plus **OpenRGB SDK (`127.0.0.1:6742`)** fallback and a 6-color custom pattern builder.
- **Interactive LCD Theme Studio (`400×400` & `480×480`):** Drag-and-drop canvas designer with Round/Square shape support, custom wallpapers/gradients, outer rings, live sensor widgets, and Wayland screen mirroring.
- **Desktop Integration:** System tray icon (`Show / Hide`, `Start Minimized to Tray`, clean `Quit`), `--show` flag, persistent window size/position, and headless `systemd` boot service.

## Motherboard Sensor Driver (Nuvoton NCT6687D)

Many newer AMD AM5 (B650/X670/X870) and Intel (Z690/Z790/Z890) motherboards use the **Nuvoton NCT6687-R** Super-I/O sensor chip. Installing the `nct6687d` DKMS kernel driver exposes motherboard fan headers (`CPU Fan`, `Pump Fan`, `System Fan #1–#6`) and `CPU Vcore` (used for live AMD Ryzen CPU wattage) in **System Monitor** and **LCD Theme Studio**:

```bash
# Arch Linux / Garuda / CachyOS
paru -S nct6687d-dkms
sudo modprobe nct6687
echo nct6687 | sudo tee /etc/modules-load.d/nct6687.conf
```

## Compatibility & Other Fan Control Software
- **CoolerControl (`coolercontrold`):** Fully compatible—CoolerControl can manage motherboard PWM headers and GPU fans alongside Lian Li Suite. (If `coolercontrol-liqctld` is installed, `install.sh` disables it automatically so it does not claim Lian Li USB devices.)
- **`lianli-linux` (`lianli-daemon.service`):** Must not run simultaneously because both claim the same L-Wireless USB dongle and LCD endpoints.

## Installation

### Option 1: Arch Linux / Garuda / CachyOS (`makepkg`)
```bash
git clone https://github.com/petey9y/lianli-suite.git
cd lianli-suite
makepkg -si
```

### Option 2: Clone from GitHub (Any Linux Distro)
```bash
git clone https://github.com/petey9y/lianli-suite.git

cd lianli-suite
chmod +x install.sh
./install.sh
```

### Option 3: Release Tarball
```bash
tar -xzvf lianli-suite-1.2.0.tar.gz
cd lianli-suite
chmod +x install.sh
./install.sh
```

## Command-Line Options
- `python3 main.py` — Launch GUI (respects **Start Minimized to Tray** preference)
- `python3 main.py --show` — Force window visible on launch even when minimized-to-tray is enabled
- `python3 main.py --headless` — Apply saved fan curves, RGB lighting, and LCD themes without opening a GUI window
