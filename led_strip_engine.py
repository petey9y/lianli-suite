import colorsys, fcntl, glob, math, os, random, socket, struct, subprocess, threading, time
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QSpinBox, QPushButton, QGroupBox, QSlider, QColorDialog, QLineEdit, QCheckBox
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt, QTimer

VENDOR_VIDS = {"msi": ("00000DB0",), "asus": ("00000B05",), "gigabyte": ("0000048D",), "asrock": ("000026CE",)}
VENDOR_CHOICES = (("auto", "Auto-Detect (HID / SDK)"), ("msi", "MSI Mystic Light (HID)"), ("asus", "ASUS Aura USB (HID)"), ("gigabyte", "Gigabyte Fusion 2.0 (HID)"), ("asrock", "ASRock Polychrome (HID)"), ("openrgb", "OpenRGB SDK Server"))
ZONE_LABELS = {
    "msi": ("JARGB 3 (Zone 3)", "JARGB 2 (Zone 2)", "JARGB 1 (Zone 1)", "JAF (Zone 0)"),
    "asus": ("ADD_GEN2_3 (Ch 3)", "ADD_GEN2_2 (Ch 2)", "ADD_GEN2_1 (Ch 1)", "RGB_HEADER (Ch 0)"),
    "gigabyte": ("D_LED3 (Zone 3)", "D_LED2 (Zone 2)", "D_LED1 (Zone 1)", "LED_C (Zone 0)"),
    "asrock": ("ADDR_LED3 (Ch 3)", "ADDR_LED2 (Ch 2)", "ADDR_LED1 (Ch 1)", "RGB_LED1 (Ch 0)"),
    "openrgb": ("Zone 3 (Header 3)", "Zone 2 (Header 2)", "Zone 1 (Header 1)", "Zone 0 (Header 0)"),
}
BUILTIN_MODES = ("Static Solid Color", "Two-Color Gradient", "Rainbow Wave", "Color Chase / Comet", "Knight Rider / Cylon", "Fire / Lava Flicker", "Meteor Rain", "Plasma Wave", "Twinkle Stars", "Cyberpunk Strobe", "Breathing Pulse", "CPU Temp Reactive", "Off (Blackout)")

class _MultiVendorArgbClient:
    HIDIOCSFEATURE_727 = 0xC2D74806
    HIDIOCSFEATURE_64 = 0xC0404806
    MSI_ZONE_HDR = {0: (0x08, 0x00), 1: (0x04, 0x00), 2: (0x04, 0x01), 3: (0x04, 0x02)}
    def __init__(self):
        self.fd = None; self.dev_path = None; self.active_vendor = None; self.lock = threading.Lock(); self._unlocked = set()
    def _close(self):
        if self.fd is not None:
            try: os.close(self.fd)
            except Exception: pass
        self.fd = None; self.dev_path = None; self.active_vendor = None
    def detect_vendor(self):
        for p in sorted(glob.glob("/sys/class/hidraw/hidraw*/device/uevent")):
            try:
                txt = open(p).read().upper()
                for vkey, vids in VENDOR_VIDS.items():
                    if any(v in txt for v in vids) and not (vkey == "msi" and "00000B58" in txt):
                        return vkey, "/dev/" + p.split("/")[4]
            except Exception: pass
        return None, None
    def _find_vendor_dev(self, target_vendor: str):
        if target_vendor == "auto": return self.detect_vendor()
        vids = VENDOR_VIDS.get(target_vendor, ())
        for p in sorted(glob.glob("/sys/class/hidraw/hidraw*/device/uevent")):
            try:
                txt = open(p).read().upper()
                if any(v in txt for v in vids) and not (target_vendor == "msi" and "00000B58" in txt):
                    return target_vendor, "/dev/" + p.split("/")[4]
            except Exception: pass
        return None, None
    def _send_openrgb_sdk(self, zone_idx: int, rgbs: list) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", 6742), timeout=0.35) as s:
                s.sendall(struct.pack("<4sIII", b"ORGB", 0, 50, 4) + struct.pack("<I", 4))
                cnt = len(rgbs)
                payload = struct.pack("<IH", 6 + cnt * 4, cnt) + b"".join(struct.pack("<BBBB", int(r) & 255, int(g) & 255, int(b) & 255, 0) for r, g, b in rgbs)
                s.sendall(struct.pack("<4sIII", b"ORGB", 0, 1050, len(payload)) + payload)
                return True
        except Exception: return False
    def send_leds(self, vendor_pref: str, zone_idx: int, rgbs: list) -> tuple:
        if not rgbs: return True, "idle"
        if vendor_pref == "openrgb":
            return (True, "OpenRGB SDK (60 FPS)") if self._send_openrgb_sdk(zone_idx, rgbs) else (False, "OpenRGB CLI")
        with self.lock:
            vkey, dev = self._find_vendor_dev(vendor_pref)
            if not dev:
                self._close()
                if vendor_pref == "auto" and self._send_openrgb_sdk(zone_idx, rgbs): return True, "OpenRGB SDK (60 FPS)"
                return False, "OpenRGB CLI"
            if self.fd is None or self.dev_path != dev or self.active_vendor != vkey:
                self._close()
                try:
                    if vkey == "msi" and dev not in self._unlocked:
                        self._unlocked.add(dev)
                        try: subprocess.run(["openrgb", "--noautoconnect", "-d", "0", "-m", "direct"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
                        except Exception: pass
                    self.fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK); self.dev_path = dev; self.active_vendor = vkey
                except Exception:
                    self._close(); return False, "HID Open Error"
            try:
                cnt = min(240, len(rgbs))
                if vkey == "msi":
                    b2, b3 = self.MSI_ZONE_HDR.get(int(zone_idx), (0x04, 0x02))
                    pkt = bytearray(727); pkt[0] = 0x51; pkt[1] = 0x09; pkt[2] = b2; pkt[3] = b3; pkt[6] = cnt & 0xFF
                    for i in range(cnt):
                        r, g, b = rgbs[i]; off = 7 + i * 3
                        pkt[off] = int(r) & 255; pkt[off + 1] = int(g) & 255; pkt[off + 2] = int(b) & 255
                    fcntl.ioctl(self.fd, self.HIDIOCSFEATURE_727, pkt)
                    return True, f"MSI Native HID ({dev})"
                if vkey == "asus":
                    ch = max(0, min(3, int(zone_idx)))
                    for start in range(0, cnt, 20):
                        chunk = rgbs[start:start + 20]; pkt = bytearray(65); pkt[0] = 0xEC; pkt[1] = 0x40; pkt[2] = ch; pkt[3] = start; pkt[4] = len(chunk)
                        for idx, (r, g, b) in enumerate(chunk):
                            pkt[5 + idx * 3] = int(r) & 255; pkt[6 + idx * 3] = int(g) & 255; pkt[7 + idx * 3] = int(b) & 255
                        os.write(self.fd, pkt)
                    fin = bytearray(65); fin[0] = 0xEC; fin[1] = 0x40; fin[2] = 0x80 | ch; os.write(self.fd, fin)
                    return True, f"ASUS Aura HID ({dev})"
                if vkey == "gigabyte":
                    zid = max(0, min(3, int(zone_idx)))
                    if dev not in self._unlocked:
                        self._unlocked.add(dev); init_p = bytearray(64); init_p[0] = 0xCC; init_p[1] = 0x20; init_p[2] = 0xFF
                        try: fcntl.ioctl(self.fd, self.HIDIOCSFEATURE_64, init_p)
                        except Exception: pass
                    for start in range(0, cnt, 19):
                        chunk = rgbs[start:start + 19]; pkt = bytearray(64); pkt[0] = 0xCC; pkt[1] = 0x20; pkt[2] = zid; pkt[3] = start; pkt[5] = len(chunk)
                        for idx, (r, g, b) in enumerate(chunk):
                            pkt[6 + idx * 3] = int(r) & 255; pkt[7 + idx * 3] = int(g) & 255; pkt[8 + idx * 3] = int(b) & 255
                        fcntl.ioctl(self.fd, self.HIDIOCSFEATURE_64, pkt)
                    return True, f"Gigabyte Fusion HID ({dev})"
                if vkey == "asrock":
                    zid = max(0, min(3, int(zone_idx)))
                    for start in range(0, cnt, 19):
                        chunk = rgbs[start:start + 19]; pkt = bytearray(65); pkt[0] = 0x00; pkt[1] = 0x10; pkt[2] = zid; pkt[3] = start; pkt[4] = len(chunk)
                        for idx, (r, g, b) in enumerate(chunk):
                            pkt[5 + idx * 3] = int(r) & 255; pkt[6 + idx * 3] = int(g) & 255; pkt[7 + idx * 3] = int(b) & 255
                        os.write(self.fd, pkt)
                    fin = bytearray(65); fin[0] = 0x00; fin[1] = 0x11; fin[2] = zid; os.write(self.fd, fin)
                    return True, f"ASRock Polychrome HID ({dev})"
            except Exception:
                self._close(); return False, "HID Retry"
        return False, "OpenRGB CLI"

def build_led_strips_tab(app) -> QWidget:
    w = QWidget(); lay = QVBoxLayout(w); lay.setSpacing(10); client = _MultiVendorArgbClient()
    cfg = app.state.setdefault("led_strip", {"vendor": "auto", "zone": 3, "count": 60, "mode": "Rainbow Wave", "color1": list((0, 180, 255)), "color2": list((168, 85, 247)), "brightness": 100, "speed": 65, "custom_presets": {}})
    custom_presets = cfg.setdefault("custom_presets", {})
    box = QGroupBox("Motherboard ARGB LED Strip Control (Multi-Vendor Native USB HID)")
    box.setStyleSheet("QGroupBox{font-size:13px;font-weight:bold;color:#38bdf8;border:1px solid #334155;border-radius:8px;margin-top:6px;padding-top:14px}QGroupBox::title{subcontrol-origin:margin;left:12px;padding:0 6px}")
    v = QVBoxLayout(box); v.setSpacing(8); r1 = QHBoxLayout()
    zl = QLabel("MB Header"); zl.setFixedWidth(82); zl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    zone_cb = QComboBox(); vend_cb = QComboBox(); vend_cb.addItems([x[1] for x in VENDOR_CHOICES])
    vend_cb.setCurrentIndex(next((i for i, x in enumerate(VENDOR_CHOICES) if x[0] == cfg.get("vendor", "auto")), 0))
    def _sync_zone_names():
        vk = VENDOR_CHOICES[vend_cb.currentIndex()][0]
        if vk == "auto": vk = client.detect_vendor()[0] or "msi"
        cur_z = {0: 3, 1: 2, 2: 1, 3: 0}.get(zone_cb.currentIndex(), int(cfg.get("zone", 3))) if zone_cb.count() else int(cfg.get("zone", 3))
        zone_cb.blockSignals(True); zone_cb.clear(); zone_cb.addItems(ZONE_LABELS.get(vk, ZONE_LABELS["msi"]))
        zone_cb.setCurrentIndex({3: 0, 2: 1, 1: 2, 0: 3}.get(cur_z, 0)); zone_cb.blockSignals(False)
    _sync_zone_names()
    cl = QLabel("LED Count"); cl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    cnt_sp = QSpinBox(); cnt_sp.setRange(1, 240); cnt_sp.setValue(int(cfg.get("count", 60))); cnt_sp.setFixedWidth(72)
    r1.addWidget(zl); r1.addWidget(zone_cb, 1); r1.addSpacing(10); r1.addWidget(cl); r1.addWidget(cnt_sp); v.addLayout(r1)
    r2 = QHBoxLayout(); ml = QLabel("Strip Effect"); ml.setFixedWidth(82); ml.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    mode_cb = QComboBox()
    def _reload_modes(select_name=None):
        cur = select_name or mode_cb.currentText() or cfg.get("mode", "Rainbow Wave")
        mode_cb.blockSignals(True); mode_cb.clear()
        items = list(BUILTIN_MODES) + [f"Custom: {k}" for k in custom_presets]
        mode_cb.addItems(items)
        if cur in items: mode_cb.setCurrentText(cur)
        mode_cb.blockSignals(False)
    _reload_modes(cfg.get("mode", "Rainbow Wave"))
    vl = QLabel("Board / HID"); vl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    r2.addWidget(ml); r2.addWidget(mode_cb, 1); r2.addSpacing(8); r2.addWidget(vl); r2.addWidget(vend_cb, 1); v.addLayout(r2); r3 = QHBoxLayout()
    c1 = cfg.get("color1", list((0, 180, 255))); hx1 = f"#{c1[0]:02x}{c1[1]:02x}{c1[2]:02x}".upper()
    c1_btn = QPushButton(f"Color 1  {hx1}"); c1_btn.setStyleSheet(f"background:{hx1};color:{'#000' if sum(c1)>380 else '#fff'};font-weight:bold;padding:6px 10px")
    c2 = cfg.get("color2", list((168, 85, 247))); hx2 = f"#{c2[0]:02x}{c2[1]:02x}{c2[2]:02x}".upper()
    c2_btn = QPushButton(f"Color 2  {hx2}"); c2_btn.setStyleSheet(f"background:{hx2};color:{'#000' if sum(c2)>380 else '#fff'};font-weight:bold;padding:6px 10px")
    r3.addWidget(c1_btn); r3.addWidget(c2_btn); v.addLayout(r3); r4 = QHBoxLayout()
    bl = QLabel("Brightness"); bl.setFixedWidth(82); bl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    br_sl = QSlider(Qt.Orientation.Horizontal); br_sl.setRange(0, 100); br_sl.setValue(int(cfg.get("brightness", 100)))
    br_lbl = QLabel(f"{int(cfg.get('brightness', 100))}%"); br_lbl.setFixedWidth(42); br_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#38bdf8;background:transparent")
    r4.addWidget(bl); r4.addWidget(br_sl, 1); r4.addWidget(br_lbl); v.addLayout(r4); r5 = QHBoxLayout()
    sl = QLabel("Anim Speed"); sl.setFixedWidth(82); sl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    spd_sl = QSlider(Qt.Orientation.Horizontal); spd_sl.setRange(1, 100); spd_sl.setValue(int(cfg.get("speed", 65)))
    spd_lbl = QLabel(f"{int(cfg.get('speed', 65))}%"); spd_lbl.setFixedWidth(42); spd_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#38bdf8;background:transparent")
    r5.addWidget(sl); r5.addWidget(spd_sl, 1); r5.addWidget(spd_lbl); v.addLayout(r5); r6 = QHBoxLayout()
    b_apply = QPushButton("Apply / Start Strip"); b_apply.setStyleSheet("background:#0284c7;color:#ffffff;font-weight:bold;padding:7px 12px")
    b_off = QPushButton("Turn Off Strip"); b_off.setStyleSheet("background:#334155;color:#f87171;font-weight:bold;padding:7px 12px")
    r6.addWidget(b_apply); r6.addWidget(b_off); v.addLayout(r6)
    st_lbl = QLabel("Ready • Multi-Vendor Direct USB HID (30+ FPS)"); st_lbl.setStyleSheet("font-size:11px;color:#94a3b8;background:transparent"); v.addWidget(st_lbl)
    lay.addWidget(box)
    cbox = QGroupBox("Custom Strip Effect Builder (Create & Save Your Own)")
    cbox.setStyleSheet("QGroupBox{font-size:13px;font-weight:bold;color:#c084fc;border:1px solid #334155;border-radius:8px;margin-top:4px;padding-top:14px}QGroupBox::title{subcontrol-origin:margin;left:12px;padding:0 6px}")
    cv = QVBoxLayout(cbox); cv.setSpacing(8); cr1 = QHBoxLayout()
    nl = QLabel("Preset Name"); nl.setFixedWidth(82); nl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    cust_name_ed = QLineEdit("Neon Wave"); cust_name_ed.setPlaceholderText("My Custom Effect")
    b_save_c = QPushButton("Save & Run"); b_save_c.setStyleSheet("background:#7e22ce;color:#fff;font-weight:bold;padding:6px 10px")
    b_del_c = QPushButton("Del"); b_del_c.setStyleSheet("background:#1e293b;color:#f87171;padding:6px 8px")
    cr1.addWidget(nl); cr1.addWidget(cust_name_ed, 1); cr1.addWidget(b_save_c); cr1.addWidget(b_del_c); cv.addLayout(cr1)
    cr2 = QHBoxLayout(); pl = QLabel("Motion Style"); pl.setFixedWidth(82); pl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    cust_pat_cb = QComboBox(); cust_pat_cb.addItems(("Wave", "Bounce / Scanner", "Chase / Comet", "Sparkle / Twinkle", "Dual Split", "Pulse"))
    cust_mirror_chk = QCheckBox("Mirror Center"); cust_mirror_chk.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    cr2.addWidget(pl); cr2.addWidget(cust_pat_cb, 1); cr2.addSpacing(8); cr2.addWidget(cust_mirror_chk); cv.addLayout(cr2)
    cr3a = QHBoxLayout(); cr3b = QHBoxLayout()
    cust_cols = cfg.setdefault("builder_colors", list((list((0, 220, 255)), list((56, 189, 248)), list((168, 85, 247)), list((244, 63, 94)), list((251, 146, 60)), list((34, 197, 94)))))
    cust_cbtns = list(())
    for idx_c, lbl_c in enumerate(("C1", "C2", "C3", "C4", "C5", "C6")):
        rc, gc, bc = cust_cols[idx_c]; hxc = f"#{rc:02x}{gc:02x}{bc:02x}".upper()
        bc_btn = QPushButton(f"{lbl_c} {hxc}")
        bc_btn.setStyleSheet(f"background:{hxc};color:{'#000' if (rc+gc+bc)>380 else '#fff'};font-weight:bold;padding:5px 8px;font-size:11px")
        (cr3a if idx_c < 3 else cr3b).addWidget(bc_btn); cust_cbtns.append(bc_btn)
    cv.addLayout(cr3a); cv.addLayout(cr3b); cr4 = QHBoxLayout()
    wl = QLabel("Wave Width"); wl.setFixedWidth(82); wl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
    cust_w_sl = QSlider(Qt.Orientation.Horizontal); cust_w_sl.setRange(2, 60); cust_w_sl.setValue(18)
    cust_w_lbl = QLabel("18 LEDs"); cust_w_lbl.setFixedWidth(54); cust_w_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#c084fc;background:transparent")
    b_preview_c = QPushButton("Live Preview"); b_preview_c.setStyleSheet("background:#334155;color:#e9d5ff;font-weight:bold;padding:5px 10px")
    cr4.addWidget(wl); cr4.addWidget(cust_w_sl, 1); cr4.addWidget(cust_w_lbl); cr4.addWidget(b_preview_c); cv.addLayout(cr4)
    lay.addWidget(cbox); lay.addStretch(1)
    def _send(vendor_pref: str, zone: int, count: int, rgbs: list) -> str:
        ok, backend = client.send_leds(vendor_pref, zone, rgbs)
        if not ok:
            hexs = list(f"{int(r):02X}{int(g):02X}{int(b):02X}" for r, g, b in rgbs)
            subprocess.run(list(("openrgb", "--noautoconnect", "-d", "0", "-z", str(zone), "-sz", str(count), "-m", "direct", "-c", ",".join(hexs))), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        return backend
    def _lerpn(clist, t: float):
        n = len(clist)
        if n == 0: return list((0, 180, 255))
        if n == 1: return list(clist[0])
        t = max(0.0, min(1.0, t)) * (n - 1); idx = min(n - 2, int(t)); k = t - idx
        return list(clist[idx][j]*(1.0 - k) + clist[idx + 1][j]*k for j in range(3))
    def _lerp3(c_a, c_b, c_c, t: float): return _lerpn(list((c_a, c_b, c_c)), t)
    def _render_custom_frame(spec: dict, count: int, ph: float, sc_fn, sparks: list):
        pat = spec.get("pattern", "Wave"); clist = spec.get("colors", cust_cols)
        width = max(2, int(spec.get("width", 18))); mirror = bool(spec.get("mirror", False))
        eff_n = (count + 1) // 2 if mirror else count; half = list(())
        if pat == "Wave":
            for i in range(eff_n): half.append(sc_fn(_lerpn(clist, 0.5 + 0.5 * math.sin(((i / width) - ph) * 2.0 * math.pi))))
        elif pat == "Bounce / Scanner":
            pos = (0.5 + 0.5 * math.sin(ph * 2.0 * math.pi)) * max(1, eff_n - 1)
            for i in range(eff_n):
                d = abs(i - pos); k = max(0.0, 1.0 - (d / width))
                half.append(sc_fn(_lerpn(clist, 1.0 - k), k) if d < width else sc_fn(clist[-1], 0.08))
        elif pat == "Chase / Comet":
            hd = (ph * eff_n) % max(1, eff_n)
            for i in range(eff_n):
                d = (hd - i) % max(1, eff_n); k = max(0.0, 1.0 - (d / width))
                half.append(sc_fn(_lerpn(clist, 1.0 - k), k) if d < width else sc_fn(clist[-1], 0.08))
        elif pat == "Sparkle / Twinkle":
            while len(sparks) < eff_n: sparks.append(0.0)
            for i in range(eff_n):
                sparks[i] = 1.0 if random.random() < 0.07 else max(0.0, sparks[i] - 0.08)
                half.append(sc_fn(_lerpn(clist, sparks[i]), 0.12 + 0.88 * sparks[i]))
        elif pat == "Dual Split":
            seg = max(1, eff_n // len(clist)); u = 0.5 + 0.5 * math.sin(ph * 2.0 * math.pi)
            for i in range(eff_n): half.append(sc_fn(clist[min(len(clist) - 1, i // seg)], 0.35 + 0.65 * u))
        else:
            u = 0.5 + 0.5 * math.sin(ph * 2.0 * math.pi)
            half = list((sc_fn(_lerpn(clist, u), 0.2 + 0.8 * u),)) * eff_n
        return (half + list(reversed(half)))[:count] if mirror else half[:count]
    def _apply(force_on: bool = False, preview_spec=None):
        if force_on and mode_cb.currentText() == "Off (Blackout)" and preview_spec is None:
            mode_cb.setCurrentText(app.state.get("led_strip", {}).get("last_active_mode", "Rainbow Wave")); return
        if mode_cb.currentText() != "Off (Blackout)" and preview_spec is None:
            app.state.setdefault("led_strip", {})["last_active_mode"] = mode_cb.currentText()
        gen = getattr(app, "_strip_gen", 0) + 1; app._strip_gen = gen
        c = app.state.get("led_strip", {}); vpref = c.get("vendor", "auto"); zone = int(c.get("zone", 3)); count = max(1, int(c.get("count", 60)))
        mode = "__PREVIEW__" if preview_spec is not None else c.get("mode", "Rainbow Wave")
        col1 = c.get("color1", list((0, 180, 255))); col2 = c.get("color2", list((168, 85, 247)))
        br = max(0.0, min(1.0, int(c.get("brightness", 100)) / 100.0)); spd = max(1, int(c.get("speed", 65)))
        def _sc(rgb, m=1.0):
            k = br * m; return (int(max(0, min(255, rgb[0]*k))), int(max(0, min(255, rgb[1]*k))), int(max(0, min(255, rgb[2]*k))))
        if mode in ("Static Solid Color", "Two-Color Gradient", "Off (Blackout)"):
            if mode == "Off (Blackout)": rgbs = list(((0, 0, 0),)) * count
            elif mode == "Static Solid Color": rgbs = list((_sc(col1),)) * count
            else: rgbs = list(_sc(list(col1[j]*(1 - i/max(1, count-1)) + col2[j]*(i/max(1, count-1)) for j in range(3))) for i in range(count))
            def _send_static():
                bk = "Active"
                for _ in range(3): bk = _send(vpref, zone, count, rgbs); time.sleep(0.03)
                app._strip_backend_txt = f"{bk} • Zone {zone} ({count} LEDs) • {mode}"
            st_lbl.setText(f"Active • Zone {zone} ({count} LEDs) • {mode}")
            threading.Thread(target=_send_static, daemon=True).start(); return
        disp_m = preview_spec.get("name", "Custom") if preview_spec else mode
        st_lbl.setText(f"Running 30+ FPS • Zone {zone} ({count} LEDs) • {disp_m}")
        def _loop():
            ph = 0.0; sparks = list((0.0,)) * count; heat = list((0.0,)) * count; tick_n = 0
            while getattr(app, "_strip_gen", 0) == gen and not getattr(app, "_strip_quit", False):
                if mode == "__PREVIEW__" or mode.startswith("Custom: "):
                    sp = preview_spec if preview_spec is not None else custom_presets.get(mode[8:], {})
                    rgbs = _render_custom_frame(sp, count, ph, _sc, sparks)
                elif mode == "Rainbow Wave":
                    rgbs = list(_sc(list(x*255 for x in colorsys.hsv_to_rgb(((i/max(1, count))+ph)%1.0, 1.0, 1.0))) for i in range(count))
                elif mode == "Color Chase / Comet":
                    hd = (ph * count) % count
                    rgbs = list(_sc(col1, max(0.05, 1.0 - ((hd - i) % count)/12.0)) if ((hd - i) % count) < 12 else _sc(col2, 0.1) for i in range(count))
                elif mode == "Knight Rider / Cylon":
                    pos = (0.5 + 0.5 * math.sin(ph * 2.0 * math.pi)) * max(1, count - 1)
                    rgbs = list(_sc(col1, max(0.04, 1.0 - abs(i - pos)/9.0)) if abs(i - pos) < 9 else _sc(col2, 0.06) for i in range(count))
                elif mode == "Fire / Lava Flicker":
                    for i in range(count): heat[i] = max(0.0, min(1.0, heat[i] * 0.72 + random.uniform(0.0, 0.45)))
                    rgbs = list(_sc(_lerp3(list((180, 15, 0)), col1, col2, heat[i]), 0.35 + 0.65 * heat[i]) for i in range(count))
                elif mode == "Meteor Rain":
                    hd = (ph * count * 1.4) % count; rgbs = list(())
                    for i in range(count):
                        d = (hd - i) % count
                        rgbs.append(_sc(col1, (1.0 - d / 14.0) * (0.65 + 0.35 * random.random())) if d < 14 else (0, 0, 0))
                elif mode == "Plasma Wave":
                    rgbs = list(_sc(_lerp3(col1, col2, list((255, 255, 255)), 0.5 + 0.25 * math.sin(i * 0.22 + ph * 8.0) + 0.25 * math.cos(i * 0.11 - ph * 5.0))) for i in range(count))
                elif mode == "Twinkle Stars":
                    for i in range(count): sparks[i] = 1.0 if random.random() < 0.08 else max(0.0, sparks[i] - 0.07)
                    rgbs = list(_sc(col1 if sparks[i] > 0.3 else col2, 0.12 + 0.88 * sparks[i]) for i in range(count))
                elif mode == "Cyberpunk Strobe":
                    flip = int(ph * 18) % 2 == 0; mid = count // 2
                    rgbs = list(_sc(col1 if (i < mid) == flip else col2) for i in range(count))
                elif mode == "Breathing Pulse":
                    rgbs = list((_sc(col1, 0.15 + 0.85*(0.5 + 0.5*math.sin(ph*2.0*math.pi))),)) * count
                else:
                    t = max(0.0, min(1.0, (float(getattr(app, "last_cpu", 40.0) or 40.0) - 35.0) / 50.0))
                    rgb = list((0*(1-t*2)+245*(t*2), 180*(1-t*2)+158*(t*2), 255*(1-t*2)+11*(t*2))) if t < 0.5 else list((245*(1-(t-0.5)*2)+239*((t-0.5)*2), 158*(1-(t-0.5)*2)+68*((t-0.5)*2), 11*(1-(t-0.5)*2)+68*((t-0.5)*2)))
                    rgbs = list((_sc(rgb),)) * count
                try:
                    bk = _send(vpref, zone, count, rgbs)
                    if tick_n == 0: app._strip_backend_txt = f"{bk} (30+ FPS) • Zone {zone} • {disp_m}"
                    tick_n += 1
                except Exception: pass
                ph = (ph + 0.008 + (spd/100.0)*0.045) % 1000.0; time.sleep(0.025 if mode != "CPU Temp Reactive" else 0.5)
        threading.Thread(target=_loop, daemon=True).start()
    def _changed(*_):
        c = app.state.setdefault("led_strip", {}); c["vendor"] = VENDOR_CHOICES[vend_cb.currentIndex()][0]
        c["zone"] = {0: 3, 1: 2, 2: 1, 3: 0}.get(zone_cb.currentIndex(), 3)
        c["count"] = int(cnt_sp.value()); c["mode"] = mode_cb.currentText(); c["brightness"] = int(br_sl.value()); c["speed"] = int(spd_sl.value())
        br_lbl.setText(f"{c['brightness']}%"); spd_lbl.setText(f"{c['speed']}%"); app._save_strip_state(); _apply()
    def _pick(k: str, b: QPushButton, lbl: str):
        c = app.state.setdefault("led_strip", {}); cur = c.get(k, list((0, 180, 255)))
        init_c = QColor(int(cur[0]), int(cur[1]), int(cur[2])); QColorDialog.setCustomColor(0, init_c); col = QColorDialog.getColor(init_c, w, f"Choose LED Strip {lbl}", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid():
            rgb = list((col.red(), col.green(), col.blue())); c[k] = rgb; hx = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}".upper()
            b.setText(f"{lbl}  {hx}"); b.setStyleSheet(f"background:{hx};color:{'#000' if sum(rgb)>380 else '#fff'};font-weight:bold;padding:6px 10px")
            app._save_strip_state(); _apply()
    def _cur_custom_spec():
        return {"name": cust_name_ed.text().strip() or "Custom", "pattern": cust_pat_cb.currentText(), "colors": list(list(x) for x in cust_cols), "width": int(cust_w_sl.value()), "mirror": bool(cust_mirror_chk.isChecked())}
    def _pick_cust_col(idx_c: int, btn_c: QPushButton, lbl_c: str):
        cur = cust_cols[idx_c]
        init_c = QColor(int(cur[0]), int(cur[1]), int(cur[2])); QColorDialog.setCustomColor(idx_c, init_c); col = QColorDialog.getColor(init_c, w, f"Choose Custom {lbl_c} Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid():
            rgb = list((col.red(), col.green(), col.blue())); cust_cols[idx_c] = rgb; hx = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}".upper()
            btn_c.setText(f"{lbl_c} {hx}"); btn_c.setStyleSheet(f"background:{hx};color:{'#000' if sum(rgb)>380 else '#fff'};font-weight:bold;padding:5px 8px;font-size:11px"); app._save_strip_state()
            _apply(preview_spec=_cur_custom_spec())
    def _save_custom():
        sp = _cur_custom_spec(); nm = sp["name"]; custom_presets[nm] = sp; full_nm = f"Custom: {nm}"
        _reload_modes(full_nm); app.state.setdefault("led_strip", {})["mode"] = full_nm; app._save_strip_state(); _apply()
    def _del_custom():
        cur = mode_cb.currentText()
        if cur.startswith("Custom: "):
            custom_presets.pop(cur[8:], None); _reload_modes("Rainbow Wave"); app.state.setdefault("led_strip", {})["mode"] = "Rainbow Wave"; app._save_strip_state(); _apply()
    for idx_c, (btn_c, lbl_c) in enumerate(zip(cust_cbtns, ("C1", "C2", "C3", "C4", "C5", "C6"))):
        btn_c.clicked.connect(lambda _=False, i=idx_c, b=btn_c, l=lbl_c: _pick_cust_col(i, b, l))
    cust_w_sl.valueChanged.connect(lambda val: (cust_w_lbl.setText(f"{val} LEDs"), _apply(preview_spec=_cur_custom_spec())))
    cust_pat_cb.currentTextChanged.connect(lambda *_: _apply(preview_spec=_cur_custom_spec()))
    cust_mirror_chk.toggled.connect(lambda *_: _apply(preview_spec=_cur_custom_spec()))
    b_preview_c.clicked.connect(lambda: _apply(preview_spec=_cur_custom_spec()))
    b_save_c.clicked.connect(_save_custom); b_del_c.clicked.connect(_del_custom)
    vend_cb.currentIndexChanged.connect(lambda *_: (_sync_zone_names(), _changed()))
    zone_cb.currentIndexChanged.connect(_changed); cnt_sp.valueChanged.connect(_changed); mode_cb.currentTextChanged.connect(_changed)
    br_sl.valueChanged.connect(_changed); spd_sl.valueChanged.connect(_changed)
    c1_btn.clicked.connect(lambda: _pick("color1", c1_btn, "Color 1")); c2_btn.clicked.connect(lambda: _pick("color2", c2_btn, "Color 2"))
    b_apply.clicked.connect(lambda: _apply(True)); b_off.clicked.connect(lambda: mode_cb.setCurrentText("Off (Blackout)"))
    st_tmr = QTimer(w); st_tmr.timeout.connect(lambda: st_lbl.setText(getattr(app, "_strip_backend_txt", "")) if getattr(app, "_strip_backend_txt", "") and st_lbl.text() != app._strip_backend_txt else None); st_tmr.start(500)
    QTimer.singleShot(1200, _apply)
    return w
