#!/usr/bin/env python3
import ctypes, pathlib, struct, threading, time
import usb.core, usb.util

SUITE_DIR = pathlib.Path(__file__).resolve().parent
_tuz = ctypes.CDLL(str(SUITE_DIR / "libtinyuz.so"))
_tuz.tuz_max_compressed_size.argtypes = [ctypes.c_size_t]
_tuz.tuz_max_compressed_size.restype = ctypes.c_size_t
_tuz.tuz_compress_mem.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t]
_tuz.tuz_compress_mem.restype = ctypes.c_size_t

def tinyuz_compress(raw_bytes: bytes) -> bytes:
    max_sz = _tuz.tuz_max_compressed_size(len(raw_bytes))
    out_buf = ctypes.create_string_buffer(max_sz)
    written = _tuz.tuz_compress_mem(raw_bytes, len(raw_bytes), out_buf, max_sz, 4096)
    if written == 0:
        raise RuntimeError("tinyuz compression failed")
    return out_buf.raw[:written]

TX_IDS = ((0x0416, 0x8040), (0x1A86, 0xE304))
RX_IDS = ((0x0416, 0x8041), (0x1A86, 0xE305))
EP_OUT, EP_IN = 0x01, 0x81

def build_tl_frame(fan_count: int, outer_rgb, brightness: float = 1.0) -> bytes:
    o_col = [max(0, min(255, int(round(v * brightness)))) for v in outer_rgb]
    buf = bytearray()
    for _ in range(max(1, fan_count) * 26):
        buf.extend(o_col)
    return bytes(buf)

def build_slinf_frame(fan_count: int, center_rgb, inner_rgb, outer_rgb, brightness: float = 1.0, per_fan_zones=None) -> bytes:
    scale = lambda c: [max(0, min(255, int(round(v * brightness)))) for v in c]
    buf = bytearray()
    for f_i in range(max(1, fan_count)):
        if per_fan_zones and f_i < len(per_fan_zones) and per_fan_zones[f_i]:
            fz = per_fan_zones[f_i]
            c_col = scale(fz.get("Center", center_rgb))
            i_col = scale(fz.get("Inner", inner_rgb))
            o_col = scale(fz.get("Outer", outer_rgb))
        else:
            c_col, i_col, o_col = scale(center_rgb), scale(inner_rgb), scale(outer_rgb)
        fan = [[0, 0, 0]] * 44
        for idx in range(0, 8):
            fan[idx] = c_col
        for idx in (*range(8, 18), *range(26, 36)):
            fan[idx] = i_col
        for idx in (*range(18, 26), *range(36, 44)):
            fan[idx] = o_col
        for px in fan:
            buf.extend(px)
    return bytes(buf)

class WirelessEngine:
    def __init__(self):
        self.lock = threading.RLock()
        self.tx = None
        self.rx = None
        self.devices = {}
        self.master_mac = b"\x00" * 6
        self.master_ch = 8
        self.last_tx_time = 0.0
        self.running = False
        self.unbind_hold = False
        self.slot_counters = {}
        self.desired_effects = {}

    def _open_usb(self, vid_pids):
        for vid, pid in vid_pids:
            dev = usb.core.find(idVendor=vid, idProduct=pid)
            if dev is not None:
                try:
                    if dev.is_kernel_driver_active(0):
                        dev.detach_kernel_driver(0)
                except Exception:
                    pass
                try:
                    usb.util.claim_interface(dev, 0)
                except Exception:
                    pass
                return dev
        return None

    def connect(self) -> bool:
        with self.lock:
            if self.tx is None:
                self.tx = self._open_usb(TX_IDS)
            if self.rx is None:
                self.rx = self._open_usb(RX_IDS)
            return (self.tx is not None) and (self.rx is not None)

    def close(self):
        with self.lock:
            for d in (self.tx, self.rx):
                if d is not None:
                    try:
                        usb.util.release_interface(d, 0)
                        usb.util.dispose_resources(d)
                    except Exception:
                        pass
            self.tx = None
            self.rx = None

    def discover_master(self):
        if not self.connect():
            return
        with self.lock:
            for ch in (8, 2, 4, 6, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38):
                try:
                    cmd = bytes([0x11, ch]) + b"\x00" * 62
                    self.tx.write(EP_OUT, cmd, timeout=200)
                    rep = bytes(self.tx.read(EP_IN, 64, timeout=200))
                    if len(rep) >= 10 and rep[0] == 0x11 and rep[2:8] != b"\x00" * 6:
                        self.master_mac = rep[2:8]
                        self.master_ch = ch
                        return
                except Exception:
                    pass

    def poll_devices(self) -> dict:
        if not self.connect():
            return self.devices
        with self.lock:
            try:
                try:
                    while True:
                        self.rx.read(EP_IN, 512, timeout=10)
                except Exception:
                    pass
                cmd = b"\x10\x02" + b"\x00" * 62
                self.rx.write(EP_OUT, cmd, timeout=300)
                buf = bytearray()
                for _ in range(4):
                    try:
                        chunk = bytes(self.rx.read(EP_IN, 512, timeout=80))
                        if not chunk:
                            break
                        buf.extend(chunk)
                        if len(buf) >= 4 and len(buf) >= 4 + buf[1] * 42:
                            break
                    except Exception:
                        break
                resp = bytes(buf)
                if len(resp) >= 4:
                    count = min(resp[1], 26)
                    for i in range(count):
                        off = 4 + i * 42
                        if off + 42 > len(resp):
                            break
                        rec = resp[off:off + 42]
                        if rec[41] != 0x1C:
                            continue
                        mac_b = rec[0:6]
                        mst_b = rec[6:12]
                        ch, rx_t, dev_t, fcnt = rec[12], rec[13], rec[18], rec[19]
                        if dev_t == 0xFF:
                            self.master_mac = mac_b
                            self.master_ch = ch
                            continue
                        if mst_b != b"\x00" * 6:
                            self.master_mac = mst_b
                        eff_now = bytes(rec[20:24])
                        rpms = struct.unpack(">4H", rec[28:36])
                        pwms = list(rec[36:40])
                        mac_str = ":".join(f"{b:02x}" for b in mac_b)
                        self.devices[mac_str] = {
                            "mac": mac_b,
                            "mac_str": mac_str,
                            "bound_master": mst_b,
                            "bound": (mst_b != b"\x00" * 6),
                            "channel": ch,
                            "rx_type": rx_t,
                            "device_type": dev_t,
                            "fan_count": fcnt,
                            "coolant_c": rec[27],
                            "effect_index": eff_now,
                            "rpms": list(rpms),
                            "pwms": pwms,
                            "is_aio": (mac_str == "45:8f:75:e5:66:e1" or dev_t in (1, 2)),
                        }
            except Exception:
                self.rx = None
        return self.devices

    def _send_rf_frame(self, channel: int, rx_target: int, rf_data: bytes):
        if len(rf_data) != 240:
            raise ValueError("RF frame must be 240 bytes")
        if not self.connect():
            raise RuntimeError("TX wireless dongle not connected")
        with self.lock:
            if getattr(self, "_tx_ch", None) != channel:
                try:
                    self.tx.write(EP_OUT, bytes([0x11, channel]) + b"\x00" * 62, timeout=200)
                    self.tx.read(EP_IN, 64, timeout=200)
                    self._tx_ch = channel
                    time.sleep(0.004)
                except Exception:
                    pass
            now = time.monotonic()
            if now - self.last_tx_time < 0.012:
                time.sleep(0.012 - (now - self.last_tx_time))
            for chunk_idx in range(4):
                pkt = bytearray(64)
                pkt[0] = 0x10
                pkt[1] = chunk_idx
                pkt[2] = channel
                pkt[3] = rx_target
                pkt[4:64] = rf_data[chunk_idx * 60:(chunk_idx + 1) * 60]
                self.tx.write(EP_OUT, bytes(pkt), timeout=300)
                time.sleep(0.001)
            self.last_tx_time = time.monotonic()

    def send_clock_sync(self, cpu_temp: int = 40, gpu_temp: int = 40):
        import datetime
        now = datetime.datetime.now()
        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x14
        rf[8:14] = self.master_mac
        rf[14:46] = b"\x14" * 32
        rf[46:53] = struct.pack(">HBBBBB", now.year, now.month, now.day, now.hour, now.minute, now.second)
        rf[53:60] = b"\x14" * 7
        self._send_rf_frame(8, 0xFF, bytes(rf))

    def set_bind_lock(self, locked: bool = True):
        if self.master_mac == b"\x00" * 6:
            self.discover_master()
        if self.master_mac == b"\x00" * 6:
            return
        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x15
        rf[2:8] = b"\xff" * 6
        rf[8:14] = self.master_mac
        rf[14] = 0xFF if locked else 0x00
        for _ in range(3):
            self._send_rf_frame(self.master_ch or 8, 0xFF, bytes(rf))
            time.sleep(0.05)

    def bind_wireless_device(self, mac_str: str, bind: bool = True, timeout_s: float = 12.0) -> bool:
        self.unbind_hold = (not bind)
        if self.master_mac == b"\x00" * 6:
            self.discover_master()
        if self.master_mac == b"\x00" * 6:
            return False
        dev = self.devices.get(mac_str)
        target_mac = dev["mac"] if dev else bytes.fromhex(mac_str.replace(":", ""))
        ch = dev["channel"] if dev and dev.get("channel") else (self.master_ch or 8)
        rx = dev["rx_type"] if dev and dev.get("rx_type") else 0x02
        for _ in range(3):
            rf_dev = bytearray(240)
            rf_dev[0] = 0x12
            rf_dev[1] = 0x15
            rf_dev[2:8] = target_mac
            rf_dev[8:14] = self.master_mac
            rf_dev[14] = 0xFF if bind else 0x00
            self._send_rf_frame(ch, rx, bytes(rf_dev))
            time.sleep(0.08)
            rf_bc = bytearray(240)
            rf_bc[0] = 0x12
            rf_bc[1] = 0x15
            rf_bc[2:8] = b"\xff" * 6
            rf_bc[8:14] = self.master_mac
            rf_bc[14] = 0xFF if bind else 0x00
            self._send_rf_frame(ch, 0xFF, bytes(rf_bc))
            time.sleep(0.25)
        return True

    def set_aio_theme(self, mac_str: str, theme_idx: int = 0):
        dev = self.devices.get(mac_str)
        if not dev or self.master_mac == b"\x00" * 6:
            return
        slot_idx = (self.slot_counters.get(mac_str, 0) % 254) + 1
        self.slot_counters[mac_str] = slot_idx
        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x19
        rf[2:8] = dev["mac"]
        rf[8:14] = self.master_mac
        rf[14] = dev["rx_type"] or 0x02
        rf[15] = dev["channel"] or self.master_ch
        rf[16] = slot_idx
        rf[17] = max(0, min(12, int(theme_idx)))
        self._send_rf_frame(dev["channel"] or 8, dev["rx_type"] or 0x02, bytes(rf))

    def set_aio_pump(self, mac_str: str, duty_pct: int, cpu_temp: int = 40, gpu_temp: int = 40):
        if self.unbind_hold:
            return
        dev = self.devices.get(mac_str)
        if not dev or self.master_mac == b"\x00" * 6:
            return
        pct = max(0, min(100, int(duty_pct)))
        target_rpm = max(1800, min(3200, int(round(1800 + pct * 14.0))))
        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x21
        rf[2:8] = dev["mac"]
        rf[8:14] = self.master_mac
        rf[14] = dev["rx_type"] or 0x02
        rf[15] = dev["channel"] or self.master_ch
        rf[18] = max(0, min(255, int(cpu_temp)))
        rf[19] = 0x02
        rf[20] = max(0, min(255, int(gpu_temp)))
        rf[21] = 0x03
        struct.pack_into(">H", rf, 22, target_rpm)
        rf[24] = 0x02
        rf[25:31] = b"\x01\x01\x01\x01\x01\x00"
        rf[31:43] = b"\xff" * 12
        rf[43] = 0x64
        rf[44:48] = b"\x01\x07\x04\x75"
        self._send_rf_frame(dev["channel"] or 8, dev["rx_type"] or 0x02, bytes(rf))

    def set_fan_pwm(self, mac_str: str, duty_pct: int):
        if self.unbind_hold and mac_str == "45:8f:75:e5:66:e1":
            return
        dev = self.devices.get(mac_str)
        if not dev or self.master_mac == b"\x00" * 6:
            return
        pwm_byte = max(0, min(255, int(round(duty_pct * 2.55))))
        if 0 < pwm_byte < 38:
            pwm_byte = 38
        fcnt = dev["fan_count"]
        slots = [pwm_byte if i < fcnt else 0 for i in range(4)]
        if dev["is_aio"]:
            slots[3] = pwm_byte
        slot_idx = (self.slot_counters.get(mac_str, 0) % 254) + 1
        self.slot_counters[mac_str] = slot_idx

        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x10
        rf[2:8] = dev["mac"]
        rf[8:14] = self.master_mac
        rf[14] = dev["rx_type"]
        rf[15] = dev["channel"]
        rf[16] = slot_idx
        rf[17:21] = bytes(slots)
        self._send_rf_frame(dev["channel"] or self.master_ch, dev["rx_type"], bytes(rf))

    def set_aio_ring_rgb(self, mac_str: str, rgb, enabled: bool = True):
        dev = self.devices.get(mac_str)
        if not dev or self.master_mac == b"\x00" * 6:
            return
        col = [max(0, min(255, int(x))) for x in rgb] if enabled else [0, 0, 0]
        fcnt = min(4, max(0, int(dev.get("fan_count") or 0)))
        led_cnt = (fcnt + 1) * 24
        raw = bytes(col * led_cnt)
        comp = tinyuz_compress(raw)
        f_total = 1
        f_total = 1
        inv_ticks = 160
        inv_frac = 0
        h = 0x811C9DC5
        hdr_tail = comp + struct.pack(">HBHBHHB", inv_ticks, inv_frac, 1, led_cnt & 0xFF, 0, 0, 0)
        for b in hdr_tail:
            h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
        eff_idx = bytearray(struct.pack(">I", h))
        if f_total > 1:
            eff_idx[0] &= 0x7F
            if eff_idx[0] == 0:
                eff_idx[0] = 0x05
        else:
            eff_idx[0] |= 0x80
        self.desired_effects[mac_str] = bytes(eff_idx)

        total_pkts = ((len(comp) + 219) // 220) + 1
        for idx in range(total_pkts):
            pkt = bytearray(240)
            pkt[0] = 0x12
            pkt[1] = 0x20
            pkt[2:8] = dev["mac"]
            pkt[8:14] = self.master_mac
            pkt[14:18] = eff_idx
            pkt[18] = idx
            pkt[19] = total_pkts
            if idx == 0:
                pkt[20:24] = struct.pack(">I", len(comp))
                pkt[25:27] = struct.pack(">H", f_total)
                pkt[27] = led_cnt & 0xFF
                pkt[30:32] = struct.pack(">H", inv_ticks)
                pkt[32:34] = struct.pack(">H", inv_ticks)
                pkt[34] = inv_frac
                pkt[35] = 1 if f_total > 1 else 0
            else:
                off = (idx - 1) * 220
                chunk = comp[off:off + 220]
                pkt[20:20 + len(chunk)] = chunk
            repeats = 1
            for _ in range(repeats):
                self._send_rf_frame(dev["channel"] or self.master_ch, 0xFF, bytes(pkt))
                if repeats > 1:
                    time.sleep(0.002)

    def set_mb_rgb_sync(self, mac_str: str, enabled: bool, slave_idx: int = 0):
        dev = self.devices.get(mac_str)
        if not dev or dev.get("is_aio"):
            return
        seq = (self.slot_counters.get(mac_str, 0) + 1) & 0xFF
        self.slot_counters[mac_str] = seq
        rf = bytearray(240)
        rf[0] = 0x12
        rf[1] = 0x27
        rf[2:8] = dev["mac"]
        rf[8:14] = self.master_mac
        rf[14] = dev["rx_type"]
        rf[15] = self.master_ch or dev["channel"]
        rf[16] = slave_idx & 0xFF
        rf[17] = seq
        rf[20] = 1 if enabled else 0
        if enabled:
            self.desired_effects.pop(mac_str, None)
        self._send_rf_frame(dev["channel"] or self.master_ch, 0xFF, bytes(rf))

    def set_zone_rgb(self, mac_str: str, center_rgb, inner_rgb, outer_rgb, brightness: float = 1.0, tl_enabled: bool = True, tl_color=None, tl_brightness=None, per_fan_zones=None, raw_frames: bytes = None, frame_count: int = 1, inv_ticks: int = 160):
        dev = self.devices.get(mac_str)
        if not dev or dev["is_aio"]:
            return
        fcnt = min(4, max(1, dev["fan_count"]))
        f_total = max(1, int(frame_count))
        t_ticks = max(12, min(600, int(inv_ticks)))
        if mac_str == "cf:a5:87:e5:66:e1":
            led_cnt = fcnt * 26
            if raw_frames is not None:
                raw = raw_frames
            else:
                if not tl_enabled:
                    tl_col = [0, 0, 0]
                elif tl_color is not None:
                    tl_col = list(tl_color)
                elif tuple(outer_rgb) != (0, 0, 0):
                    tl_col = outer_rgb
                elif tuple(inner_rgb) != (0, 0, 0):
                    tl_col = inner_rgb
                else:
                    tl_col = center_rgb
                tl_br = float(brightness if tl_brightness is None else tl_brightness)
                raw = build_tl_frame(fcnt, tl_col, tl_br)
        else:
            led_cnt = fcnt * 44
            if raw_frames is not None:
                raw = raw_frames
            else:
                raw = build_slinf_frame(fcnt, center_rgb, inner_rgb, outer_rgb, brightness, per_fan_zones=per_fan_zones)
        comp = tinyuz_compress(raw)
        inv_ticks = t_ticks
        inv_frac = 0
        h = 0x811C9DC5
        hdr_tail = comp + struct.pack(">HBHBHHB", inv_ticks, inv_frac, f_total, led_cnt & 0xFF, 0, 0, 0)
        for b in hdr_tail:
            h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
        eff_idx = bytearray(struct.pack(">I", h))
        if f_total > 1:
            eff_idx[0] &= 0x7F
            if eff_idx[0] == 0:
                eff_idx[0] = 0x05
        else:
            eff_idx[0] |= 0x80
        self.desired_effects[mac_str] = bytes(eff_idx)

        total_pkts = ((len(comp) + 219) // 220) + 1
        for idx in range(total_pkts):
            pkt = bytearray(240)
            pkt[0] = 0x12
            pkt[1] = 0x20
            pkt[2:8] = dev["mac"]
            pkt[8:14] = self.master_mac
            pkt[14:18] = eff_idx
            pkt[18] = idx
            pkt[19] = total_pkts
            if idx == 0:
                pkt[20:24] = struct.pack(">I", len(comp))
                pkt[25:27] = struct.pack(">H", f_total)
                pkt[27] = led_cnt & 0xFF
                pkt[30:32] = struct.pack(">H", inv_ticks)
                pkt[32:34] = struct.pack(">H", inv_ticks)
                pkt[34] = inv_frac
                pkt[35] = 1 if f_total > 1 else 0
            else:
                off = (idx - 1) * 220
                chunk = comp[off:off + 220]
                pkt[20:20 + len(chunk)] = chunk
            repeats = 1
            for _ in range(repeats):
                self._send_rf_frame(dev["channel"] or self.master_ch, 0xFF, bytes(pkt))
                if repeats > 1:
                    time.sleep(0.002)
