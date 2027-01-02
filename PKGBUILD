# Maintainer: Gary C <casper1922@proton.me>
pkgname=lianli-suite
pkgver=1.2.0
pkgrel=1
pkgdesc="Direct USB/RF Fan, RGB & Dual LCD Controller for Lian Li Wireless Devices"
arch=('x86_64')
url="https://github.com/petey9y/lianli-suite"
license=('GPL-3.0-or-later')
depends=(
    'python'
    'python-pyqt6'
    'python-pyusb'
    'python-pillow'
    'python-psutil'
    'libusb'
    'systemd'
    'polkit'
)
optdepends=(
    'grim: Wayland desktop screen mirroring for HydroShift II 480x480 LCD'
)
install=${pkgname}.install
source=("${pkgname}-${pkgver}.tar.gz::${url}/archive/refs/tags/v${pkgver}.tar.gz")
sha256sums=('6c0298136e7cafeae98583a160049bb665007a5c4af11caae77b278789a408dc')

package() {
    cd "$srcdir/${pkgname}-${pkgver}"

    install -d "$pkgdir/usr/share/lianli-suite"
    cp -r *.py *.so *.svg *.png watch_dials watch_hands LICENSE "$pkgdir/usr/share/lianli-suite/"

    install -d "$pkgdir/usr/bin"
    printf '#!/bin/sh\nexec /usr/bin/python3 /usr/share/lianli-suite/main.py "$@"\n' > "$pkgdir/usr/bin/lianli-suite"
    chmod 755 "$pkgdir/usr/bin/lianli-suite"

    install -Dm644 icon.png "$pkgdir/usr/share/icons/hicolor/256x256/apps/lianli-standalone.png"
    install -Dm644 icon.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/lianli-standalone.svg"
    install -Dm644 lianli-standalone.desktop "$pkgdir/usr/share/applications/lianli-standalone.desktop"

    install -Dm644 60-lianli-suite.rules "$pkgdir/usr/lib/udev/rules.d/60-lianli-suite.rules"
    install -Dm644 50-lianli-suite.rules "$pkgdir/usr/share/polkit-1/rules.d/50-lianli-suite.rules"
}
