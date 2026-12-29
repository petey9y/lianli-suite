import io, math, os, subprocess, threading
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

VIDEO_PATH = "/home/lnx/alianimages/videos/Video_100p_v03.mp4"

def _load_font(paths, size: int):
    for p in paths:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def _interp_color(stops, pct: float):
    pct = max(0.0, min(100.0, float(pct)))
    if pct <= stops[0][0]:
        return stops[0][1]
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= pct <= p1:
            t = (pct - p0) / max(0.001, p1 - p0)
            return tuple(int(round(c0[k] + t * (c1[k] - c0[k]))) for k in range(3))
    return stops[-1][1]

class RedBackThemeRenderer:
    def __init__(self):
        self._frames = []
        self._loading = False
        self._loaded = False
        self._idx = 0
        self._lock = threading.Lock()
        self._f_clock = _load_font(("/usr/share/fonts/TTF/FiraCode-SemiBold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"), 32)
        self._f_gpu = _load_font(("/usr/share/fonts/TTF/FiraCode-SemiBold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"), 28)
        self._f_pump_lbl = _load_font(("/home/lnx/.local/share/fonts/Cousine Bold Italic for Powerline.ttf", "/usr/share/fonts/TTF/DejaVuSans-BoldOblique.ttf"), 30)
        self._f_pump_val = _load_font(("/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",), 42)
        self._f_rpm = _load_font(("/home/lnx/.local/share/fonts/Arimo Bold Italic for Powerline.ttf", "/usr/share/fonts/TTF/DejaVuSans-BoldOblique.ttf"), 30)
        self._f_cpu_val = _load_font(("/usr/share/fonts/TTF/FiraCode-SemiBold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"), 40)
        self._f_cpu_lbl = _load_font(("/usr/share/fonts/TTF/FiraCode-SemiBold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"), 32)
        self._f_sub = _load_font(("/usr/share/fonts/TTF/FiraCode-SemiBold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"), 17)

    def ensure_loaded(self):
        if self._loaded or self._loading:
            return
        self._loading = True
        threading.Thread(target=self._decode_video, daemon=True).start()

    def _decode_video(self):
        try:
            if os.path.exists(VIDEO_PATH) and os.path.exists("/usr/bin/ffmpeg"):
                cmd = [
                    "/usr/bin/ffmpeg", "-i", VIDEO_PATH,
                    "-vf", "fps=10,scale=480:480:flags=bilinear",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
                ]
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                frame_bytes = 480 * 480 * 3
                frames = []
                while len(frames) < 160:
                    raw = proc.stdout.read(frame_bytes)
                    if len(raw) < frame_bytes:
                        break
                    frames.append(Image.frombytes("RGB", (480, 480), raw))
                proc.kill()
                if frames:
                    with self._lock:
                        self._frames = frames
        except Exception:
            pass
        finally:
            self._loaded = True
            self._loading = False

    def _next_bg(self) -> Image.Image:
        self.ensure_loaded()
        with self._lock:
            if self._frames:
                im = self._frames[self._idx % len(self._frames)].copy()
                self._idx += 1
                return im
        bg = Image.new("RGB", (480, 480), (42, 6, 10))
        d = ImageDraw.Draw(bg)
        for r in range(230, 10, -10):
            c = int(18 + (230 - r) * 0.25)
            d.ellipse((240 - r, 240 - r, 240 + r, 240 + r), fill=(min(140, c * 2), 8, 14))
        return bg

    @staticmethod
    def _draw_arc_gauge(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, start_deg: float, sweep_deg: float, pct: float, width: int, stops):
        bbox = (cx - radius, cy - radius, cx + radius, cy + radius)
        draw.arc(bbox, start=start_deg, end=start_deg + sweep_deg, fill=(30, 30, 30), width=width)
        fill_deg = sweep_deg * max(0.0, min(1.0, pct / 100.0))
        if fill_deg > 1.0:
            segs = max(1, int(fill_deg / 4.0))
            step = fill_deg / segs
            for s in range(segs):
                a0 = start_deg + s * step
                a1 = a0 + step + 0.8
                seg_pct = ((s + 0.5) / segs) * pct
                col = _interp_color(stops, seg_pct)
                draw.arc(bbox, start=a0, end=a1, fill=col, width=width)

    @staticmethod
    def _draw_hbar(draw: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float, pct: float, stops):
        x0, y0 = cx - w / 2.0, cy - h / 2.0
        x1, y1 = cx + w / 2.0, cy + h / 2.0
        draw.rectangle((x0, y0, x1, y1), fill=(30, 30, 30))
        clamped = max(0.0, min(100.0, float(pct)))
        fw = w * (clamped / 100.0)
        if fw >= 1.0:
            col = _interp_color(stops, clamped)
            draw.rectangle((x0, y0, x0 + fw, y1), fill=col)

    def render_jpg(self, cpu_c: float, gpu_c: float, pump_rpm: int, cpu_load: float, gpu_load: float, ram_pct: float, rotation: int = 0) -> bytes:
        im = self._next_bg()
        d = ImageDraw.Draw(im)

        # 1. Top Digital Clock: (230, 33)
        now_txt = datetime.now().strftime("%a %b %d  %-I:%M %p")
        d.text((235, 36), now_txt, font=self._f_clock, fill=(223, 240, 150), anchor="mm")

        # 2. Top-Left GPU Label & Temp Bar: (106, 110) & (116, 138)
        d.text((112, 110), f"GPU {int(round(gpu_c))}°", font=self._f_gpu, fill=(69, 238, 148), anchor="mm")
        gpu_temp_pct = (max(0.0, min(80.0, float(gpu_c))) / 80.0) * 100.0
        self._draw_hbar(d, 122, 138, 165, 13, gpu_temp_pct, ((0.0, (28, 41, 217)), (62.5, (173, 234, 30)), (85.0, (232, 26, 26)), (100.0, (232, 26, 26))))

        # 3. Bottom-Left Pump Radial Gauge (cx=142, cy=340, r=112)
        p_val = int(pump_rpm or 0)
        p_pct = (max(0.0, min(3200.0, float(p_val))) / 3200.0) * 100.0
        self._draw_arc_gauge(
            d, 142, 340, 112, 104.0, 330.0, p_pct, 14,
            ((0.0, (15, 195, 208)), (46.0, (26, 49, 155)), (72.0, (226, 245, 10)), (92.0, (245, 8, 8)), (100.0, (245, 8, 8)))
        )
        d.text((142, 282), "Pump", font=self._f_pump_lbl, fill=(10, 241, 110), anchor="mm")
        d.text((142, 338), f"{p_val}" if p_val > 0 else "--", font=self._f_pump_val, fill=(149, 241, 142), anchor="mm")
        d.text((142, 392), "rpm", font=self._f_rpm, fill=(11, 238, 109), anchor="mm")

        # 4. Middle-Right CPU Speedometer & Outer Gradient Arc (cx=368, cy=182, r=88)
        c_pct = max(0.0, min(100.0, float(cpu_c)))
        self._draw_arc_gauge(
            d, 368, 182, 90, 137.0, 268.0, c_pct, 8,
            ((0.0, (54, 132, 242)), (48.0, (54, 132, 242)), (74.0, (176, 240, 57)), (100.0, (242, 20, 20)))
        )
        # 10 Speedometer ticks
        for ti in range(11):
            ang = math.radians(135.0 + (ti / 10.0) * 270.0)
            x_in, y_in = 368 + math.cos(ang) * 72, 182 + math.sin(ang) * 72
            x_out, y_out = 368 + math.cos(ang) * 82, 182 + math.sin(ang) * 82
            d.line((x_in, y_in, x_out, y_out), fill=(95, 245, 125), width=2)
        # Speedometer Needle
        n_ang = math.radians(135.0 + (c_pct / 100.0) * 270.0)
        nx, ny = 368 + math.cos(n_ang) * 76, 182 + math.sin(n_ang) * 76
        px, py = -math.sin(n_ang) * 5, math.cos(n_ang) * 5
        d.polygon([(368 + px, 182 + py), (368 - px, 182 - py), (nx, ny)], fill=(235, 97, 97), outline=(30, 244, 129))
        d.text((368, 214), f"{int(round(cpu_c))}°", font=self._f_cpu_val, fill=(201, 235, 65), anchor="mm")
        d.text((368, 264), "CPU", font=self._f_cpu_lbl, fill=(57, 242, 137), anchor="mm")

        # 5. Bottom-Right Load-Cpu-Gpu & Ram % Used Horizontal Bars
        bar_stops = ((0.0, (45, 50, 194)), (25.0, (45, 50, 194)), (72.0, (166, 228, 51)), (100.0, (234, 30, 30)))
        d.text((368, 324), "Load-Cpu-Gpu", font=self._f_sub, fill=(67, 244, 149), anchor="mm")
        self._draw_hbar(d, 368, 354, 152, 13, cpu_load, bar_stops)
        self._draw_hbar(d, 368, 384, 152, 13, gpu_load, bar_stops)
        self._draw_hbar(d, 368, 416, 152, 13, ram_pct, ((0.0, (48, 48, 228)), (25.0, (48, 48, 228)), (50.0, (196, 231, 82)), (100.0, (238, 30, 30))))
        d.text((368, 444), "Ram % Used", font=self._f_sub, fill=(53, 238, 108), anchor="mm")

        if rotation in (90, 180, 270):
            im = im.rotate(-rotation, expand=False)
        for q in (76, 64, 52, 42, 32):
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=q)
            data = buf.getvalue()
            if len(data) <= 98000:
                return data
        return data
