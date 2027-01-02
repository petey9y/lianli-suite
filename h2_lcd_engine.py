from gauge_needles import draw_special_gauge, GAUGE_STYLE_KEYS
import math
#!/usr/bin/env python3
import io, time, struct, datetime, threading
import usb.core, usb.util
from Crypto.Cipher import DES
from PIL import Image, ImageDraw, ImageFont

H2_VID = 0x1CBE
H2_PID = 0xA034
DES_KEY = b"slv3tuzx"
PACKET_BUF_LEN = 102_400

CMD_ROTATE = 0x0D
CMD_BRIGHTNESS = 0x0E
CMD_FRAME_RATE = 0x0F
CMD_SYNC_CLOCK = 0x33
CMD_STOP_CLOCK = 0x34
CMD_PUSH_JPG = 0x65
CMD_PUSH_PNG = 0x66
CMD_CLEAR_PNG = 0x67
CMD_STOP_PLAY = 0x7B
CMD_DESKTOP_MODE = 0x96
CMD_THEME_OFF = 0x0B


def _pkcs7_pad(data: bytes) -> bytes:
    pad_len = 8 - (len(data) % 8)
    return data + bytes([pad_len] * pad_len)


class HydroShift2LcdEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.dev = None
        self.initialized = False
        self.start_mono = time.monotonic()
        self.last_ts = 0
        self.brightness = 100
        self.rotation = 0

    def _build_packet_header(self, cmd: int, params: bytes = b"") -> bytes:
        buf = bytearray(500)
        buf[0] = cmd & 0xFF
        buf[2] = 0x1A
        buf[3] = 0x6D
        raw_ms = int((time.monotonic() - self.start_mono) * 1000) & 0xFFFFFFFF
        ts = (self.last_ts + 1) & 0xFFFFFFFF if raw_ms <= self.last_ts else raw_ms
        self.last_ts = ts
        struct.pack_into("<I", buf, 4, ts)
        if params:
            limit = min(len(params), 492)
            buf[8 : 8 + limit] = params[:limit]
        encrypted = DES.new(DES_KEY, DES.MODE_CBC, DES_KEY).encrypt(_pkcs7_pad(bytes(buf)))
        frame = bytearray(512)
        frame[:504] = encrypted[:504]
        frame[510] = 0xA1
        frame[511] = 0x1A
        return bytes(frame)

    def connect(self) -> bool:
        with self.lock:
            if self.dev is not None:
                return True
            dev = usb.core.find(idVendor=H2_VID, idProduct=H2_PID)
            if dev is None:
                return False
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
            return True

    def _exchange_reply(self, payload: bytes) -> bytes:
        if not self.connect():
            return b""
        with self.lock:
            try:
                self.dev.write(0x01, payload, timeout=2000)
                return bytes(self.dev.read(0x81, 512, timeout=300))
            except Exception:
                return b""

    def read_coolant_c(self) -> float:
        rep = b""
        if len(rep) >= 16 and rep[8] == 0x0B:
            val = rep[13]
            if 10 <= val <= 90:
                return float(val)
        return 0.0

    def _exchange(self, payload: bytes, read_reply: bool = True) -> bool:
        if not self.connect():
            return False
        with self.lock:
            try:
                self.dev.write(0x01, payload, timeout=2000)
                if read_reply:
                    try:
                        self.dev.read(0x81, 512, timeout=300)
                    except Exception:
                        pass
                return True
            except Exception:
                try:
                    usb.util.dispose_resources(self.dev)
                except Exception:
                    pass
                self.dev = None
                self.initialized = False
                return False

    def ensure_init(self):
        if not self.initialized:
            self._exchange(self._build_packet_header(CMD_STOP_PLAY))
            time.sleep(0.08)
            self._exchange(self._build_packet_header(CMD_ROTATE, bytes([0])))
            time.sleep(0.06)
            self._exchange(self._build_packet_header(CMD_FRAME_RATE, bytes([30])))
            self._exchange(self._build_packet_header(CMD_STOP_CLOCK))
            self._exchange(self._build_packet_header(CMD_CLEAR_PNG))
            blank = Image.new("RGBA", (480, 480), (0, 0, 0, 0))
            ImageDraw.Draw(blank).rectangle((472, 0, 480, 480), fill=(0, 0, 0, 255))
            pbuf = io.BytesIO()
            blank.save(pbuf, format="PNG")
            png_b = pbuf.getvalue()
            phdr = self._build_packet_header(CMD_PUSH_PNG, struct.pack(">I", len(png_b)))
            ppkt = bytearray(PACKET_BUF_LEN)
            ppkt[:512] = phdr
            ppkt[512 : 512 + len(png_b)] = png_b
            self._exchange(bytes(ppkt))
            self.initialized = True

    def set_rotation(self, deg: int) -> bool:
        self.rotation = ((int(deg) // 90) % 4) * 90
        self.ensure_init()
        arg = bytes([(self.rotation // 90) % 4])
        ok = self._exchange(self._build_packet_header(CMD_ROTATE, arg), read_reply=True)
        time.sleep(0.06)
        self._exchange(self._build_packet_header(CMD_ROTATE, arg), read_reply=True)
        return ok

    def set_brightness(self, val: int) -> bool:
        level = max(0, min(100, int(val)))
        self.brightness = level
        self.ensure_init()
        return self._exchange(self._build_packet_header(CMD_BRIGHTNESS, bytes([level])), read_reply=True)

    def send_jpeg_bytes(self, jpg_bytes: bytes) -> bool:
        if not jpg_bytes or len(jpg_bytes) > PACKET_BUF_LEN - 512:
            return False

        self.ensure_init()
        header = self._build_packet_header(CMD_PUSH_JPG, struct.pack(">I", len(jpg_bytes)))
        pkt = bytearray(PACKET_BUF_LEN)
        pkt[:512] = header
        pkt[512 : 512 + len(jpg_bytes)] = jpg_bytes
        return self._exchange(bytes(pkt), read_reply=True)

    @staticmethod
    def encode_image_file(path: str, rotation: int = 0) -> bytes:
        img = Image.open(path).convert("RGB")
        w, h = img.size
        side = min(w, h)
        x0, y0 = (w - side) // 2, (h - side) // 2
        img = img.crop((x0, y0, x0 + side, y0 + side)).resize((480, 480), Image.Resampling.LANCZOS)
        if rotation:
            img = img.rotate(-rotation, expand=False)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        return buf.getvalue()

    @staticmethod
    def render_telemetry_jpg(
        cpu_temp: float,
        gpu_temp: float,
        pump_rpm: int, coolant_c: float = 0.0, show_coolant: bool = False,
        accent=(0, 180, 255),
        rotation: int = 0,
        font_pts=None,
        positions=None,
        item_colors=None,
        arc_mode: str = "CPU / GPU",
        split_rings: bool = True,
        extra_items=None,
        ring_style: str = "",
        tick_len: int = 12,
        tick_width: int = 3,
    ) -> bytes:
        fp = font_pts or {}
        pos = positions or {}
        cols = item_colors or {}

        c_left = tuple(cols.get("Left Arc", accent))
        c_right = tuple(cols.get("Right Arc", (168, 85, 247)))
        c_solid = tuple(cols.get("Solid Ring", c_left))
        c_cpu_lbl = tuple(cols.get("CPU Label", (148, 163, 184)))
        c_cpu_tmp = tuple(cols.get("CPU Temp", (248, 250, 252)))
        c_gpu_lbl = tuple(cols.get("GPU Label", (148, 163, 184)))
        c_gpu_tmp = tuple(cols.get("GPU Temp", (248, 250, 252)))
        c_pump = tuple(cols.get("Pump RPM", accent))
        c_clk = tuple(cols.get("Clock", (148, 163, 184))); c_liq = tuple(cols.get("Coolant", (56, 189, 248)))

        pt_cpu_lbl = max(14, min(72, int(fp.get("CPU Label", 26))))
        pt_gpu_lbl = max(14, min(72, int(fp.get("GPU Label", 26))))
        pt_cpu = max(28, min(130, int(fp.get("CPU Temp", 82))))
        pt_gpu = max(28, min(130, int(fp.get("GPU Temp", 82))))
        pt_pump = max(18, min(72, int(fp.get("Pump RPM", 36))))
        pt_clk = max(16, min(64, int(fp.get("Clock", 28)))); pt_liq = max(16, min(64, int(fp.get("Coolant", 24))))

        x_cpu_lbl, y_cpu_lbl = pos.get("CPU Label", (160, 122))
        x_cpu_tmp, y_cpu_tmp = pos.get("CPU Temp", (160, 194))
        x_gpu_lbl, y_gpu_lbl = pos.get("GPU Label", (320, 122))
        x_gpu_tmp, y_gpu_tmp = pos.get("GPU Temp", (320, 194))
        x_pump, y_pump = pos.get("Pump RPM", (240, 304))
        x_clk, y_clk = pos.get("Clock", (240, 368)); x_liq, y_liq = pos.get("Coolant", (240, 396))

        img = Image.new("RGB", (480, 480), (10, 14, 22))
        draw = ImageDraw.Draw(img)

        cpu_pct = max(0.0, min(1.0, (cpu_temp - 25.0) / 65.0))
        gpu_pct = max(0.0, min(1.0, (gpu_temp - 25.0) / 65.0)) if gpu_temp > 0 else 0.0
        pump_pct = max(0.0, min(1.0, (pump_rpm - 1500.0) / 1800.0)) if pump_rpm > 0 else 0.0; liq_pct = max(0.0, min(1.0, (coolant_c - 20.0) / 35.0)) if coolant_c > 0 else 0.0

        box = (14, 14, 466, 466)
        r_style = ring_style or ("dual_arcs" if split_rings else "solid_ring")
        if r_style in GAUGE_STYLE_KEYS:
            n_pct = cpu_pct if "CPU" in arc_mode else (gpu_pct if "GPU" in arc_mode else (pump_pct if "Pump" in arc_mode else (liq_pct if "Coolant" in arc_mode else max(cpu_pct, gpu_pct))))
            draw_special_gauge(draw, 480, r_style, pct=n_pct, tick_len=int(tick_len), tick_width=int(tick_width), needle_color=tuple(cols.get("Tick Color", c_left)), ring_color=c_left, label_text=arc_mode)
        elif r_style == "minimal_ticks":
            cx = cy = 240
            rad = 226
            t_l = max(4, min(48, int(tick_len)))
            t_w = max(1, min(16, int(tick_width)))
            c_tick = tuple(cols.get("Tick Color", c_left))
            for deg in range(0, 360, 15):
                a = math.radians(deg)
                x1, y1 = cx + int((rad - t_l) * math.cos(a)), cy + int((rad - t_l) * math.sin(a))
                x2, y2 = cx + int(rad * math.cos(a)), cy + int(rad * math.sin(a))
                draw.line((x1, y1, x2, y2), fill=c_tick, width=t_w)
        elif not split_rings:
            draw.ellipse(box, outline=(28, 38, 54), width=18)
            s_pct = (
                cpu_pct
                if arc_mode == "CPU Temp"
                else gpu_pct if arc_mode == "GPU Temp" else pump_pct if arc_mode == "Pump RPM" else liq_pct if arc_mode == "Coolant Temp" else max(cpu_pct, gpu_pct)
            )
            if s_pct > 0.01:
                draw.arc(box, start=-90, end=-90 + int(360 * s_pct), fill=c_solid, width=18)
        else:
            l_pct, r_pct = (
                (gpu_pct, cpu_pct)
                if arc_mode == "GPU / CPU"
                else (cpu_pct, pump_pct) if arc_mode == "CPU / Pump" else (cpu_pct, liq_pct) if arc_mode == "CPU / Coolant" else (liq_pct, gpu_pct) if arc_mode == "Coolant / GPU" else (cpu_pct, gpu_pct)
            )
            draw.arc(box, start=96, end=264, fill=(28, 38, 54), width=18)
            if l_pct > 0.01:
                draw.arc(box, start=96, end=96 + int(168 * l_pct), fill=c_left, width=18)
            draw.arc(box, start=276, end=84, fill=(28, 38, 54), width=18)
            if r_pct > 0.01:
                span = int(168 * r_pct)
                draw.arc(box, start=(84 - span) % 360, end=84, fill=c_right, width=18)

        def _font(sz):
            try:
                return ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", sz)
            except Exception:
                return ImageFont.load_default()

        draw.text((int(x_cpu_lbl), int(y_cpu_lbl)), "CPU", fill=c_cpu_lbl, font=_font(pt_cpu_lbl), anchor="mm")
        draw.text((int(x_cpu_tmp), int(y_cpu_tmp)), f"{cpu_temp:.0f}°", fill=c_cpu_tmp, font=_font(pt_cpu), anchor="mm")
        draw.line((240, 108, 240, 240), fill=(45, 55, 72), width=3)
        draw.text((int(x_gpu_lbl), int(y_gpu_lbl)), "GPU", fill=c_gpu_lbl, font=_font(pt_gpu_lbl), anchor="mm")
        draw.text((int(x_gpu_tmp), int(y_gpu_tmp)), f"{gpu_temp:.0f}°" if gpu_temp > 0 else "--", fill=c_gpu_tmp, font=_font(pt_gpu), anchor="mm")
        draw.line((96, 258, 384, 258), fill=(45, 55, 72), width=3)
        draw.text((int(x_pump), int(y_pump)), f"PUMP {pump_rpm}", fill=c_pump, font=_font(pt_pump), anchor="mm")
        draw.text((int(x_clk), int(y_clk)), datetime.datetime.now().strftime("%I:%M %p"), fill=c_clk, font=_font(pt_clk), anchor="mm")
        if show_coolant: draw.text((int(x_liq), int(y_liq)), f"LIQ {coolant_c:.0f}°" if coolant_c > 0 else "LIQ --", fill=c_liq, font=_font(pt_liq), anchor="mm")
        for lbl_k, val_txt, def_xy, def_col in (extra_items or ()):
            ex_x, ex_y = pos.get(lbl_k, def_xy)
            ex_pt = int(fp.get(lbl_k, 18))
            ex_col = tuple(cols.get(lbl_k, def_col))
            draw.text((int(ex_x), int(ex_y)), str(val_txt), fill=ex_col, font=_font(ex_pt), anchor="mm")
        if rotation:
            img = img.rotate(-rotation, expand=False)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        return buf.getvalue()

    def close(self):
        with self.lock:
            if self.dev is not None:
                try:
                    usb.util.release_interface(self.dev, 0)
                    usb.util.dispose_resources(self.dev)
                except Exception:
                    pass
                self.dev = None
