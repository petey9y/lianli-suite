from gauge_needles import draw_special_gauge, GAUGE_STYLE_KEYS
import math
#!/usr/bin/env python3
import datetime, glob, io, pathlib, struct, subprocess, threading, time
import usb.core, usb.util
from Crypto.Cipher import DES
from PIL import Image, ImageDraw, ImageFont

DES_KEY = b"slv3tuzx"
TL_LCD_VID, TL_LCD_PID = 0x1CBE, 0x0006
EP_OUT, EP_IN = 0x01, 0x81
PACKET_BUF_LEN = 102_400

def _pkcs7_pad(data: bytes, block: int = 8) -> bytes:
    pad = block - (len(data) % block)
    return data + bytes([pad]) * pad

def read_gpu_temp() -> float:
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        p = pathlib.Path(hw)
        try:
            name = (p / "name").read_text().strip().lower()
            if name in ("amdgpu", "nouveau", "radeon") and (p / "temp1_input").exists():
                return int((p / "temp1_input").read_text().strip()) / 1000.0
        except Exception:
            pass
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
            timeout=0.4, stderr=subprocess.DEVNULL
        ).decode().strip().splitlines()[0]
        return float(out)
    except Exception:
        return 0.0

class TlLcdEngine:
    def __init__(self, dev_index: int = 0):
        self.dev_index = int(dev_index)
        self.lock = threading.Lock()
        self.dev = None
        self.initialized = False
        self.start_mono = time.monotonic()
        self.last_ts = 0

    @staticmethod
    def list_devices():
        devs = list(usb.core.find(find_all=True, idVendor=TL_LCD_VID, idProduct=TL_LCD_PID) or [])
        devs.sort(key=lambda d: (getattr(d, "bus", 0), getattr(d, "address", 0)))
        return devs

    def _next_ts(self) -> int:
        raw = int((time.monotonic() - self.start_mono) * 1000) & 0xFFFFFFFF
        ts = (self.last_ts + 1) if raw <= self.last_ts else raw
        self.last_ts = ts
        return ts

    def build_header(self, cmd: int, params: bytes = b"") -> bytes:
        buf = bytearray(504)
        buf[0] = cmd
        buf[2] = 0x1A
        buf[3] = 0x6D
        buf[4:8] = struct.pack("<I", self._next_ts())
        n = min(len(params), 496)
        buf[8:8 + n] = params[:n]
        cipher = DES.new(DES_KEY, DES.MODE_CBC, iv=DES_KEY)
        return cipher.encrypt(_pkcs7_pad(bytes(buf), 8))

    def build_winusb_header(self, cmd: int, params: bytes = b"") -> bytes:
        buf = bytearray(500)
        buf[0] = cmd
        buf[2] = 0x1A
        buf[3] = 0x6D
        buf[4:8] = struct.pack("<I", self._next_ts())
        n = min(len(params), 492)
        buf[8:8 + n] = params[:n]
        cipher = DES.new(DES_KEY, DES.MODE_CBC, iv=DES_KEY)
        enc = cipher.encrypt(_pkcs7_pad(bytes(buf), 8))
        out = bytearray(512)
        out[:504] = enc
        out[510] = 0xA1
        out[511] = 0x1A
        return bytes(out)

    def connect(self) -> bool:
        with self.lock:
            if self.dev is not None:
                return True
            devs = self.list_devices()
            if self.dev_index >= len(devs):
                return False
            dev = devs[self.dev_index]
            try:
                if dev.is_kernel_driver_active(0):
                    dev.detach_kernel_driver(0)
            except Exception:
                pass
            try:
                usb.util.claim_interface(dev, 0)
            except Exception:
                pass
            self.dev = dev
            self.initialized = False
            return True

    def close(self):
        with self.lock:
            if self.dev is not None:
                try:
                    usb.util.release_interface(self.dev, 0)
                    usb.util.dispose_resources(self.dev)
                except Exception:
                    pass
                self.dev = None
                self.initialized = False

    def _ensure_init(self):
        if self.initialized:
            return
        try:
            self.dev.write(EP_OUT, self.build_winusb_header(0x80), timeout=1000)
            try:
                self.dev.read(EP_IN, 512, timeout=20)
            except Exception:
                pass
            self.dev.write(EP_OUT, self.build_header(0x0F, bytes([120])), timeout=1000)
            try:
                self.dev.read(EP_IN, 512, timeout=100)
            except Exception:
                pass
            self.dev.write(EP_OUT, self.build_header(0x0A), timeout=1000)
            try:
                self.dev.read(EP_IN, 512, timeout=100)
            except Exception:
                pass
            self.initialized = True
        except Exception:
            self.dev = None
            raise

    def set_brightness(self, pct: int):
        if not self.connect():
            return
        with self.lock:
            try:
                self._ensure_init()
                val = max(0, min(100, int(pct)))
                self.dev.write(EP_OUT, self.build_header(0x0E, bytes([val])), timeout=1000)
                try:
                    self.dev.read(EP_IN, 511, timeout=150)
                except Exception:
                    pass
            except Exception:
                self.dev = None

    def send_jpeg_bytes(self, jpg_bytes: bytes) -> bool:
        if len(jpg_bytes) > PACKET_BUF_LEN - 512:
            raise ValueError(f"JPEG payload too large: {len(jpg_bytes)} bytes")
        if not self.connect():
            return False
        with self.lock:
            try:
                self._ensure_init()
                hdr = self.build_header(0x65, struct.pack(">I", len(jpg_bytes)))
                pkt = bytearray(PACKET_BUF_LEN)
                pkt[:512] = hdr
                pkt[512:512 + len(jpg_bytes)] = jpg_bytes
                self.dev.write(EP_OUT, bytes(pkt), timeout=2000)
                try:
                    self.dev.read(EP_IN, 511, timeout=150)
                except Exception:
                    pass
                return True
            except Exception:
                self.dev = None
                return False

    @staticmethod
    def encode_image_file(path: str, rotation: int = 0) -> bytes:
        img = Image.open(path).convert("RGB")
        if rotation:
            img = img.rotate(-rotation, expand=True)
        w, h = img.size
        side = min(w, h)
        left, top = (w - side) // 2, (h - side) // 2
        img = img.crop((left, top, left + side, top + side)).resize((400, 400), Image.Resampling.LANCZOS)
        for q in (90, 82, 72, 60, 48):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=q, optimize=True)
            data = buf.getvalue()
            if len(data) <= PACKET_BUF_LEN - 512:
                return data
        raise RuntimeError("Could not compress image under 101 KB")

    @staticmethod
    def render_telemetry_jpg(cpu_temp: float, gpu_temp: float, pump_rpm: int, coolant_c: float = 0.0, show_coolant: bool = False, accent=(0, 180, 255), rotation: int = 0, font_pts=None, positions=None, item_colors=None, arc_mode: str = "CPU / GPU", split_rings: bool = True, extra_items=None, ring_style: str = "", tick_len: int = 16, tick_width: int = 4) -> bytes:
        fp = font_pts or {}
        pos = positions or {}
        cols = item_colors or {}

        c_left_ring = tuple(cols.get("Left Arc", cols.get("CPU Ring", accent)))
        c_solid_ring = tuple(cols.get("Solid Ring", c_left_ring))
        c_right_ring = tuple(cols.get("Right Arc", cols.get("GPU Ring", (168, 85, 247))))
        c_cpu_lbl = tuple(cols.get("CPU Label", (148, 163, 184)))
        c_cpu_tmp = tuple(cols.get("CPU Temp", (248, 250, 252)))
        c_gpu_lbl = tuple(cols.get("GPU Label", (148, 163, 184)))
        c_gpu_tmp = tuple(cols.get("GPU Temp", (248, 250, 252)))
        c_pump = tuple(cols.get("Pump RPM", accent))
        c_clk = tuple(cols.get("Clock", (148, 163, 184))); c_liq = tuple(cols.get("Coolant", (56, 189, 248)))

        pt_cpu_lbl = max(12, min(64, int(fp.get("CPU Label", 22))))
        pt_gpu_lbl = max(12, min(64, int(fp.get("GPU Label", 22))))
        pt_cpu = max(24, min(110, int(fp.get("CPU Temp", 68))))
        pt_gpu = max(24, min(110, int(fp.get("GPU Temp", 68))))
        pt_pump = max(16, min(64, int(fp.get("Pump RPM", 30))))
        pt_clk = max(14, min(56, int(fp.get("Clock", 24)))); pt_liq = max(14, min(56, int(fp.get("Coolant", 20))))

        x_cpu_lbl, y_cpu_lbl = pos.get("CPU Label", (134, 102))
        x_cpu_tmp, y_cpu_tmp = pos.get("CPU Temp", (134, 162))
        x_gpu_lbl, y_gpu_lbl = pos.get("GPU Label", (266, 102))
        x_gpu_tmp, y_gpu_tmp = pos.get("GPU Temp", (266, 162))
        x_pump, y_pump = pos.get("Pump RPM", (200, 252))
        x_clk, y_clk = pos.get("Clock", (200, 306)); x_liq, y_liq = pos.get("Coolant", (200, 336))

        img = Image.new("RGB", (400, 400), (10, 14, 22))
        draw = ImageDraw.Draw(img)

        cpu_pct = max(0.0, min(1.0, (cpu_temp - 25.0) / 65.0))
        gpu_pct = max(0.0, min(1.0, (gpu_temp - 25.0) / 65.0)) if gpu_temp > 0 else 0.0
        pump_pct = max(0.0, min(1.0, (pump_rpm - 1500.0) / 1800.0)) if pump_rpm > 0 else 0.0; liq_pct = max(0.0, min(1.0, (coolant_c - 20.0) / 35.0)) if coolant_c > 0 else 0.0

        box = (12, 12, 388, 388)
        r_style = ring_style or ("dual_arcs" if split_rings else "solid_ring")
        if r_style in GAUGE_STYLE_KEYS:
            n_pct = cpu_pct if "CPU" in arc_mode else (gpu_pct if "GPU" in arc_mode else (pump_pct if "Pump" in arc_mode else (liq_pct if "Coolant" in arc_mode else max(cpu_pct, gpu_pct))))
            draw_special_gauge(draw, 400, r_style, pct=n_pct, tick_len=int(tick_len), tick_width=int(tick_width), needle_color=tuple(cols.get("Tick Color", c_left_ring)), ring_color=c_left_ring, label_text=arc_mode)
        elif r_style == "minimal_ticks":
            cx = cy = 200
            rad = 188
            t_l = max(4, min(48, int(tick_len)))
            t_w = max(1, min(16, int(tick_width)))
            c_tick = tuple(cols.get("Tick Color", c_left_ring))
            for deg in range(0, 360, 15):
                a = math.radians(deg)
                x1, y1 = cx + int((rad - t_l) * math.cos(a)), cy + int((rad - t_l) * math.sin(a))
                x2, y2 = cx + int(rad * math.cos(a)), cy + int(rad * math.sin(a))
                draw.line((x1, y1, x2, y2), fill=c_tick, width=t_w)
        elif not split_rings:
            draw.ellipse(box, outline=(28, 38, 54), width=16)
            if arc_mode == "CPU Temp":
                s_pct = cpu_pct
            elif arc_mode == "GPU Temp":
                s_pct = gpu_pct
            elif arc_mode == "Pump RPM":
                s_pct = pump_pct
            elif arc_mode == "Coolant Temp":
                s_pct = liq_pct
            else:
                s_pct = max(cpu_pct, gpu_pct)
            if s_pct > 0.01:
                draw.arc(box, start=-90, end=-90 + int(360 * s_pct), fill=c_solid_ring, width=16)
        else:
            if arc_mode == "GPU / CPU":
                l_pct, r_pct = gpu_pct, cpu_pct
            elif arc_mode == "CPU / Pump":
                l_pct, r_pct = cpu_pct, pump_pct
            elif arc_mode == "CPU / Coolant":
                l_pct, r_pct = cpu_pct, liq_pct
            elif arc_mode == "Coolant / GPU":
                l_pct, r_pct = liq_pct, gpu_pct
            else:
                l_pct, r_pct = cpu_pct, gpu_pct

            draw.arc(box, start=96, end=264, fill=(28, 38, 54), width=16)
            if l_pct > 0.01:
                draw.arc(box, start=96, end=96 + int(168 * l_pct), fill=c_left_ring, width=16)

            draw.arc(box, start=276, end=84, fill=(28, 38, 54), width=16)
            if r_pct > 0.01:
                span = int(168 * r_pct)
                st_ang = (84 - span) % 360
                draw.arc(box, start=st_ang, end=84, fill=c_right_ring, width=16)

        def _f(sz):
            try:
                return ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", sz)
            except Exception:
                return ImageFont.load_default()

        draw.text((int(x_cpu_lbl), int(y_cpu_lbl)), "CPU", fill=c_cpu_lbl, font=_f(pt_cpu_lbl), anchor="mm")
        draw.text((int(x_cpu_tmp), int(y_cpu_tmp)), f"{cpu_temp:.0f}°", fill=c_cpu_tmp, font=_f(pt_cpu), anchor="mm")
        draw.line((200, 90, 200, 200), fill=(45, 55, 72), width=3)
        draw.text((int(x_gpu_lbl), int(y_gpu_lbl)), "GPU", fill=c_gpu_lbl, font=_f(pt_gpu_lbl), anchor="mm")
        gpu_txt = f"{gpu_temp:.0f}°" if gpu_temp > 0 else "--"
        draw.text((int(x_gpu_tmp), int(y_gpu_tmp)), gpu_txt, fill=c_gpu_tmp, font=_f(pt_gpu), anchor="mm")
        draw.line((82, 214, 318, 214), fill=(45, 55, 72), width=3)
        draw.text((int(x_pump), int(y_pump)), f"PUMP {pump_rpm}", fill=c_pump, font=_f(pt_pump), anchor="mm")
        now_s = datetime.datetime.now().strftime("%I:%M %p")
        draw.text((int(x_clk), int(y_clk)), now_s, fill=c_clk, font=_f(pt_clk), anchor="mm")
        if show_coolant: draw.text((int(x_liq), int(y_liq)), f"LIQ {coolant_c:.0f}°" if coolant_c > 0 else "LIQ --", fill=c_liq, font=_f(pt_liq), anchor="mm")
        for lbl_k, val_txt, def_xy, def_col in (extra_items or ()):
            ex_x, ex_y = pos.get(lbl_k, def_xy)
            draw.text((int(ex_x), int(ex_y)), str(val_txt), fill=tuple(cols.get(lbl_k, def_col)), font=_f(int(fp.get(lbl_k, 16))), anchor="mm")
        if rotation:
            img = img.rotate(-rotation, expand=False)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return buf.getvalue()
