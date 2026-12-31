#!/usr/bin/env python3
import copy, datetime, io, json, math, os, pathlib, subprocess, time
from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtCore import Qt, QPointF, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QFileDialog, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

THEMES_DIR = pathlib.Path.home() / ".config" / "lianli-suite" / "custom_themes"
THEMES_DIR.mkdir(parents=True, exist_ok=True)


def default_theme(size: int = 480) -> dict:
    s = size / 480.0
    cx = size // 2
    return {
        "name": "Cyber Neon",
        "size": int(size),
        "bg_mode": "gradient",
        "bg_color1": list((8, 14, 28)),
        "bg_color2": list((18, 36, 68)),
        "bg_image": "",
        "bg_dim": 35,
        "canvas_shape": "round",
        "ring_style": "dual_arcs",
        "ring_width": max(6, int(round(16 * s))),
        "ring_left_color": list((56, 189, 248)),
        "ring_right_color": list((168, 85, 247)),
        "divider_color": list((45, 62, 88)),
        "show_dividers": True,
        "elements": {
            "banner": {"label": "Banner Text", "text": "LIAN LI", "x": cx, "y": int(round(62 * s)), "size": max(10, int(round(18 * s))), "color": list((148, 163, 184)), "visible": True},
            "cpu_lbl": {"label": "CPU Label", "text": "CPU", "x": int(round(145 * s)), "y": int(round(122 * s)), "size": max(10, int(round(20 * s))), "color": list((56, 189, 248)), "visible": True},
            "cpu_val": {"label": "CPU Temp", "text": "{cpu}", "x": int(round(145 * s)), "y": int(round(176 * s)), "size": max(14, int(round(52 * s))), "color": list((248, 250, 252)), "visible": True},
            "gpu_lbl": {"label": "GPU Label", "text": "GPU", "x": int(round(335 * s)), "y": int(round(122 * s)), "size": max(10, int(round(20 * s))), "color": list((192, 132, 252)), "visible": True},
            "gpu_val": {"label": "GPU Temp", "text": "{gpu}", "x": int(round(335 * s)), "y": int(round(176 * s)), "size": max(14, int(round(52 * s))), "color": list((248, 250, 252)), "visible": True},
            "pump": {"label": "Pump RPM", "text": "PUMP {pump}", "x": cx, "y": int(round(268 * s)), "size": max(10, int(round(24 * s))), "color": list((74, 222, 128)), "visible": True},
            "liquid": {"label": "Liquid Temp", "text": "LIQ {liq}", "x": cx, "y": int(round(314 * s)), "size": max(10, int(round(22 * s))), "color": list((34, 211, 238)), "visible": True},
            "clock": {"label": "Clock", "text": "{clock}", "x": cx, "y": int(round(372 * s)), "size": max(10, int(round(26 * s))), "color": list((250, 204, 21)), "visible": True},
            "coolant_extra": {"label": "Coolant Temp", "text": "COOL {coolant}", "x": cx, "y": int(round(344 * s)), "size": max(10, int(round(20 * s))), "color": list((34, 211, 238)), "visible": False},
            "cpu_freq": {"label": "CPU Freq", "text": "CPU {cpu_freq}", "x": int(round(145 * s)), "y": int(round(212 * s)), "size": max(10, int(round(18 * s))), "color": list((125, 211, 252)), "visible": False},
            "gpu_freq": {"label": "GPU Freq", "text": "GPU {gpu_freq}", "x": int(round(335 * s)), "y": int(round(212 * s)), "size": max(10, int(round(18 * s))), "color": list((216, 180, 254)), "visible": False},
            "ram_used": {"label": "RAM Used", "text": "RAM {ram_used}", "x": int(round(150 * s)), "y": int(round(292 * s)), "size": max(10, int(round(18 * s))), "color": list((74, 222, 128)), "visible": False},
            "ram_avail": {"label": "RAM Avail", "text": "FREE {ram_avail}", "x": int(round(330 * s)), "y": int(round(292 * s)), "size": max(10, int(round(18 * s))), "color": list((167, 243, 208)), "visible": False},
            "ram_freq": {"label": "RAM Freq", "text": "MEM {ram_freq}", "x": cx, "y": int(round(292 * s)), "size": max(10, int(round(18 * s))), "color": list((94, 234, 212)), "visible": False},
            "cpu_load": {"label": "CPU Load %", "text": "CPU {cpu_load}", "x": int(round(145 * s)), "y": int(round(98 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "gpu_load": {"label": "GPU Load %", "text": "GPU {gpu_load}", "x": int(round(335 * s)), "y": int(round(98 * s)), "size": max(10, int(round(18 * s))), "color": list((192, 132, 252)), "visible": False},
            "vram_used": {"label": "VRAM Used", "text": "VRAM {vram_used}", "x": int(round(335 * s)), "y": int(round(338 * s)), "size": max(10, int(round(18 * s))), "color": list((244, 114, 182)), "visible": False},
            "cpu_power": {"label": "CPU Power", "text": "CPU {cpu_power}", "x": int(round(145 * s)), "y": int(round(338 * s)), "size": max(10, int(round(18 * s))), "color": list((251, 191, 36)), "visible": False},
            "gpu_power": {"label": "GPU Power", "text": "GPU {gpu_power}", "x": int(round(335 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((251, 146, 60)), "visible": False},
            "swap_used": {"label": "Swap Used", "text": "SWAP {swap_used}", "x": int(round(145 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((148, 163, 184)), "visible": False},
            "uptime": {"label": "Uptime", "text": "UP {uptime}", "x": cx, "y": int(round(408 * s)), "size": max(10, int(round(16 * s))), "color": list((148, 163, 184)), "visible": False},
        },
    }


BUILTIN_TEMPLATES = {
    "Cyber Neon": lambda sz: default_theme(sz),
    "Crimson Reactor": lambda sz: {
        **default_theme(sz),
        "name": "Crimson Reactor",
        "bg_mode": "gradient",
        "bg_color1": list((24, 6, 12)),
        "bg_color2": list((64, 12, 24)),
        "ring_style": "full_ring",
        "ring_left_color": list((248, 113, 113)),
        "ring_right_color": list((251, 146, 60)),
        "divider_color": list((90, 28, 42)),
    },
    "Stealth Carbon": lambda sz: {
        **default_theme(sz),
        "name": "Stealth Carbon",
        "bg_mode": "solid",
        "bg_color1": list((12, 14, 18)),
        "bg_color2": list((12, 14, 18)),
        "ring_style": "dual_arcs",
        "ring_left_color": list((226, 232, 240)),
        "ring_right_color": list((148, 163, 184)),
        "divider_color": list((40, 46, 56)),
    },
    "Arctic Minimal": lambda sz: {
        **default_theme(sz),
        "name": "Arctic Minimal",
        "bg_mode": "gradient",
        "bg_color1": list((10, 24, 38)),
        "bg_color2": list((18, 48, 72)),
        "ring_style": "minimal_ticks",
        "ring_left_color": list((125, 211, 252)),
        "ring_right_color": list((165, 243, 252)),
        "show_dividers": False,
    },
}


_TELEM_CACHE = {"ts": 0.0, "data": {}, "ram_freq": None, "rapl_prev": None}
EXTRA_TELEM_KEYS = ["coolant_extra", "cpu_freq", "gpu_freq", "ram_used", "ram_avail", "ram_freq", "cpu_load", "gpu_load", "vram_used", "cpu_power", "gpu_power", "swap_used", "uptime"]
def _detect_ram_freq() -> str:
    if _TELEM_CACHE["ram_freq"] is not None: return _TELEM_CACHE["ram_freq"]
    for cmd in (["lshw", "-short", "-C", "memory"], ["udevadm", "info", "--export-db"]):
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True, timeout=1.5)
            for ln in out.splitlines():
                if "SPEED_MTS=" in ln:
                    v = ln.split("=", 1)[1].strip()
                    if v.isdigit() and int(v) > 0: _TELEM_CACHE["ram_freq"] = f"{v} MT/s"; return _TELEM_CACHE["ram_freq"]
                if "MT/s" in ln or "MHz" in ln:
                    for tok in ln.split():
                        if tok.isdigit() and int(tok) >= 800: _TELEM_CACHE["ram_freq"] = f"{tok} MT/s"; return _TELEM_CACHE["ram_freq"]
        except Exception: pass
    _TELEM_CACHE["ram_freq"] = "DDR5/DDR4"; return _TELEM_CACHE["ram_freq"]
def _get_extra_telemetry() -> dict:
    now = time.monotonic()
    if now - _TELEM_CACHE["ts"] < 1.0 and _TELEM_CACHE["data"]: return _TELEM_CACHE["data"]
    d = {"{cpu_freq}": "-- GHz", "{gpu_freq}": "-- MHz", "{ram_used}": "-- GB", "{ram_avail}": "-- GB", "{ram_freq}": _detect_ram_freq(), "{cpu_load}": "--%", "{gpu_load}": "--%", "{vram_used}": "-- GB", "{cpu_power}": "-- W", "{gpu_power}": "-- W", "{swap_used}": "-- GB", "{uptime}": "--"}
    try:
        freqs = [int(p.read_text().strip()) for p in pathlib.Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq")]
        if freqs: d["{cpu_freq}"] = f"{(sum(freqs) / len(freqs)) / 1_000_000.0:.2f} GHz"
    except Exception: pass
    try:
        mem = {ln.split()[0].rstrip(":"): int(ln.split()[1]) for ln in pathlib.Path("/proc/meminfo").read_text().splitlines() if len(ln.split()) >= 2}
        tot, avail = mem.get("MemTotal", 0), mem.get("MemAvailable", 0)
        if tot > 0: d["{ram_used}"] = f"{(tot - avail) / 1048576.0:.1f} GB"; d["{ram_avail}"] = f"{avail / 1048576.0:.1f} GB"
        d["{swap_used}"] = f"{max(0, mem.get('SwapTotal', 0) - mem.get('SwapFree', 0)) / 1048576.0:.1f} GB"
    except Exception: pass
    try:
        la = float(pathlib.Path("/proc/loadavg").read_text().split()[0])
        d["{cpu_load}"] = f"{min(100.0, (la / max(1, os.cpu_count() or 1)) * 100.0):.0f}%"
    except Exception: pass
    try:
        up_s = int(float(pathlib.Path("/proc/uptime").read_text().split()[0])); hrs, rem = divmod(up_s, 3600)
        d["{uptime}"] = f"{hrs}h {rem // 60:02d}m"
    except Exception: pass
    for card in sorted(pathlib.Path("/sys/class/drm").glob("card[0-9]*/device")):
        try:
            if (card / "gpu_busy_percent").exists(): d["{gpu_load}"] = f"{int((card / 'gpu_busy_percent').read_text().strip())}%"
            if (card / "mem_info_vram_used").exists(): d["{vram_used}"] = f"{int((card / 'mem_info_vram_used').read_text().strip()) / (1024**3):.1f} GB"
            if (card / "pp_dpm_sclk").exists():
                for ln in (card / "pp_dpm_sclk").read_text().splitlines():
                    if "*" in ln:
                        mhz = "".join(c for c in ln.split(":")[1] if c.isdigit())
                        if mhz: d["{gpu_freq}"] = f"{mhz} MHz"
            for pwr_p in card.glob("hwmon/hwmon*/power1_average"):
                uw = int(pwr_p.read_text().strip())
                if uw > 0: d["{gpu_power}"] = f"{uw / 1_000_000.0:.0f} W"
        except Exception: pass
    if d["{gpu_freq}"] == "-- MHz":
        try:
            out = subprocess.check_output(["nvidia-smi", "--query-gpu=clocks.gr,utilization.gpu,memory.used,power.draw", "--format=csv,noheader,nounits"], stderr=subprocess.DEVNULL, text=True, timeout=0.8).strip()
            if out:
                gclk, gload, gmem, gpwr = [x.strip() for x in out.split(",")[:4]]
                d["{gpu_freq}"] = f"{gclk} MHz"; d["{gpu_load}"] = f"{gload}%"; d["{vram_used}"] = f"{float(gmem) / 1024.0:.1f} GB"; d["{gpu_power}"] = f"{float(gpwr):.0f} W"
        except Exception: pass
    try:
        rapl_p = pathlib.Path("/sys/class/powercap/intel-rapl:0/energy_uj")
        if rapl_p.exists():
            ej = int(rapl_p.read_text().strip()); prev = _TELEM_CACHE["rapl_prev"]; _TELEM_CACHE["rapl_prev"] = (now, ej)
            if prev and now > prev[0] and ej >= prev[1]:
                watts = ((ej - prev[1]) / 1_000_000.0) / (now - prev[0])
                if 0.5 <= watts <= 500.0: d["{cpu_power}"] = f"{watts:.0f} W"
    except Exception: pass
    _TELEM_CACHE["ts"] = now; _TELEM_CACHE["data"] = d; return d
def _load_font(px: int):
    for fp in (
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(fp, max(8, int(px)))
        except Exception:
            pass
    return ImageFont.load_default()


def render_custom_theme_image(
    theme: dict,
    cpu_temp: float = 44.0,
    gpu_temp: float = 39.0,
    pump_rpm: int = 2300,
    coolant_c: float = 31.0,
    rotation: int = 0,
    selected_key: str = "",
) -> Image.Image:
    sz = int(theme.get("size", 480))
    bg_mode = theme.get("bg_mode", "gradient")
    c1 = tuple(int(v) for v in theme.get("bg_color1", [8, 14, 28]))
    c2 = tuple(int(v) for v in theme.get("bg_color2", [18, 36, 68]))

    img = Image.new("RGB", (sz, sz), c1)
    draw = ImageDraw.Draw(img)

    if bg_mode == "gradient":
        for y in range(sz):
            t = y / max(1, sz - 1)
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            draw.line((0, y, sz, y), fill=(r, g, b))
    elif bg_mode == "image" and theme.get("bg_image"):
        try:
            p = pathlib.Path(theme["bg_image"])
            if p.exists():
                bg = Image.open(p).convert("RGB")
                w, h = bg.size
                side = min(w, h)
                bg = bg.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((sz, sz), Image.Resampling.LANCZOS)
                dim = max(0, min(90, int(theme.get("bg_dim", 35))))
                if dim > 0:
                    overlay = Image.new("RGB", (sz, sz), (0, 0, 0))
                    bg = Image.blend(bg, overlay, dim / 100.0)
                img.paste(bg, (0, 0))
                draw = ImageDraw.Draw(img)
        except Exception:
            pass

    ring_style = theme.get("ring_style", "dual_arcs")
    rw = max(4, int(theme.get("ring_width", 14)))
    lc = tuple(int(v) for v in theme.get("ring_left_color", [56, 189, 248]))
    rc = tuple(int(v) for v in theme.get("ring_right_color", [168, 85, 247]))
    pad = max(8, rw // 2 + 6)
    box = (pad, pad, sz - pad, sz - pad)

    cpu_pct = max(0.0, min(1.0, (float(cpu_temp) - 25.0) / 70.0))
    gpu_pct = max(0.0, min(1.0, (float(gpu_temp) - 25.0) / 70.0)) if gpu_temp > 0 else 0.0

    if ring_style == "dual_arcs":
        draw.arc(box, start=96, end=264, fill=(30, 41, 59), width=rw)
        if cpu_pct > 0.01:
            draw.arc(box, start=96, end=96 + int(168 * cpu_pct), fill=lc, width=rw)
        draw.arc(box, start=276, end=84, fill=(30, 41, 59), width=rw)
        if gpu_pct > 0.01:
            span = int(168 * gpu_pct)
            draw.arc(box, start=(84 - span) % 360, end=84, fill=rc, width=rw)
    elif ring_style == "full_ring":
        draw.arc(box, start=0, end=360, fill=(30, 41, 59), width=rw)
        span = int(360 * max(cpu_pct, gpu_pct))
        if span > 2:
            draw.arc(box, start=-90, end=-90 + span, fill=lc, width=rw)
    elif ring_style == "minimal_ticks":
        cx = cy = sz // 2
        rad = sz // 2 - pad
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            x1, y1 = cx + int((rad - 10) * math.cos(a)), cy + int((rad - 10) * math.sin(a))
            x2, y2 = cx + int(rad * math.cos(a)), cy + int(rad * math.sin(a))
            draw.line((x1, y1, x2, y2), fill=lc if deg < 180 else rc, width=3)

    if theme.get("show_dividers", True):
        dc = tuple(int(v) for v in theme.get("divider_color", [45, 62, 88]))
        s = sz / 480.0
        draw.line((sz // 2, int(105 * s), sz // 2, int(222 * s)), fill=dc, width=2)
        draw.line((int(95 * s), int(236 * s), sz - int(95 * s), int(236 * s)), fill=dc, width=2)

    now_s = datetime.datetime.now().strftime("%I:%M %p")
    subs = {
        "{cpu}": f"{cpu_temp:.0f}°",
        "{gpu}": f"{gpu_temp:.0f}°" if gpu_temp > 0 else "--",
        "{pump}": f"{int(pump_rpm)}",
        "{liq}": f"{coolant_c:.0f}°" if coolant_c > 0 else "--",
        "{clock}": now_s,
        "{coolant}": f"{coolant_c:.0f}°" if coolant_c > 0 else "--",
        **_get_extra_telemetry(),
    }

    for k, el in theme.get("elements", {}).items():
        if not el.get("visible", True):
            continue
        txt = str(el.get("text", ""))
        for token, val in subs.items():
            txt = txt.replace(token, val)
        x, y = int(el.get("x", sz // 2)), int(el.get("y", sz // 2))
        col = tuple(int(v) for v in el.get("color", [248, 250, 252]))
        fnt = _load_font(int(el.get("size", 22)))
        draw.text((x, y), txt, fill=col, font=fnt, anchor="mm")
        if selected_key and k == selected_key:
            bbox = draw.textbbox((x, y), txt, font=fnt, anchor="mm")
            draw.rectangle((bbox[0] - 6, bbox[1] - 4, bbox[2] + 6, bbox[3] + 4), outline=(250, 204, 21), width=2)

    if rotation:
        img = img.rotate(-int(rotation), expand=False)
    return img


def render_custom_theme_jpg(theme: dict, cpu_temp=44.0, gpu_temp=39.0, pump_rpm=2300, coolant_c=31.0, rotation=0) -> bytes:
    img = render_custom_theme_image(theme, cpu_temp=cpu_temp, gpu_temp=gpu_temp, pump_rpm=pump_rpm, coolant_c=coolant_c, rotation=rotation)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=86)
    return buf.getvalue()


class ThemeCanvasWidget(QWidget):
    elementSelected = pyqtSignal(str)
    elementMoved = pyqtSignal(str, int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(250, 250)
        self.theme = default_theme(480)
        self.selected_key = "cpu_val"
        self.dragging = False
        self.live_vals = (44.0, 39.0, 2300, 31.0)
        self.setMouseTracking(True)

    def set_theme(self, theme: dict):
        self.theme = theme
        self.update()

    def set_live(self, cpu_t: float, gpu_t: float, pump_rpm: int, liq_c: float):
        self.live_vals = (cpu_t, gpu_t, pump_rpm, liq_c)
        self.update()

    def _to_theme_coords(self, pos: QPointF):
        sz = int(self.theme.get("size", 480))
        tx = int(round((pos.x() / 250.0) * sz))
        ty = int(round((pos.y() / 250.0) * sz))
        return max(16, min(sz - 16, tx)), max(16, min(sz - 16, ty))

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            tx, ty = self._to_theme_coords(ev.position())
            best_k, best_d = None, 999999.0
            for k, el in self.theme.get("elements", {}).items():
                if not el.get("visible", True):
                    continue
                d = math.hypot(tx - int(el.get("x", 0)), ty - int(el.get("y", 0)))
                if d < best_d:
                    best_d, best_k = d, k
            if best_k and best_d <= 85:
                self.selected_key = best_k
                self.dragging = True
                self.elementSelected.emit(best_k)
                self.update()

    def mouseMoveEvent(self, ev):
        if self.dragging and self.selected_key in self.theme.get("elements", {}):
            tx, ty = self._to_theme_coords(ev.position())
            sz = int(self.theme.get("size", 480))
            cx = sz // 2
            if abs(tx - cx) <= 8:
                tx = cx
            if abs(ty - cx) <= 8:
                ty = cx
            self.theme["elements"][self.selected_key]["x"] = tx
            self.theme["elements"][self.selected_key]["y"] = ty
            self.elementMoved.emit(self.selected_key, tx, ty)
            self.update()

    def mouseReleaseEvent(self, ev):
        self.dragging = False

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cpu_t, gpu_t, pump_rpm, liq_c = self.live_vals
        pil_img = render_custom_theme_image(
            self.theme, cpu_temp=cpu_t, gpu_temp=gpu_t, pump_rpm=pump_rpm, coolant_c=liq_c,
            selected_key=self.selected_key,
        ).resize((250, 250), Image.Resampling.BILINEAR)
        qim = QImage(pil_img.tobytes("raw", "RGB"), 250, 250, 250 * 3, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(qim)
        is_sq = (self.theme.get("canvas_shape", "round") == "square")
        clip = QPainterPath()
        if is_sq:
            clip.addRoundedRect(3, 3, 244, 244, 14, 14)
        else:
            clip.addEllipse(3, 3, 244, 244)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, pix)
        if self.dragging:
            p.setPen(QPen(QColor("#38bdf8"), 1, Qt.PenStyle.DashLine))
            p.drawLine(125, 0, 125, 250)
            p.drawLine(0, 125, 250, 125)
        p.setClipping(False)
        p.setPen(QPen(QColor("#334155"), 4))
        if is_sq:
            p.drawRoundedRect(3, 3, 244, 244, 14, 14)
        else:
            p.drawEllipse(3, 3, 244, 244)
        p.end()


class ThemeDesignerWidget(QWidget):
    def __init__(self, suite):
        super().__init__()
        self.suite = suite
        saved_draft = self.suite.state.get("theme_designer_draft")
        self.cur_theme = copy.deepcopy(saved_draft) if isinstance(saved_draft, dict) else default_theme(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox("Visual LCD Theme Designer Studio (400×400 TL & 480×480 AIO)")
        v = QVBoxLayout(box)

        top_r = QHBoxLayout()
        tl_lbl = QLabel("Canvas Screen"); tl_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.screen_cb = QComboBox()
        self.screen_cb.addItems(["HydroShift II AIO LCD (480×480)", "TL Rear Fan LCD (400×400)"])
        self.screen_cb.setCurrentIndex(0 if int(self.cur_theme.get("size", 480)) == 480 else 1)
        self.screen_cb.currentIndexChanged.connect(self._on_screen_changed)
        top_r.addWidget(tl_lbl); top_r.addWidget(self.screen_cb, 1)

        tpl_lbl = QLabel("Template"); tpl_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.tpl_cb = QComboBox()
        self.tpl_cb.addItems(list(BUILTIN_TEMPLATES.keys()))
        self.tpl_cb.currentTextChanged.connect(self._on_template_selected)
        top_r.addWidget(tpl_lbl); top_r.addWidget(self.tpl_cb, 1)
        shp_lbl = QLabel("Shape"); shp_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.shape_cb = QComboBox()
        self.shape_cb.addItems(["Round", "Square"])
        self.shape_cb.setCurrentIndex(1 if self.cur_theme.get("canvas_shape", "round") == "square" else 0)
        self.shape_cb.currentIndexChanged.connect(self._on_shape_changed)
        top_r.addWidget(shp_lbl); top_r.addWidget(self.shape_cb)
        v.addLayout(top_r)

        body = QVBoxLayout()
        left_col = QVBoxLayout()
        self.canvas = ThemeCanvasWidget()
        self.canvas.set_theme(self.cur_theme)
        self.canvas.elementSelected.connect(self._sync_el_controls)
        self.canvas.elementMoved.connect(lambda *_: self._persist_draft())
        left_col.addWidget(self.canvas, 0, Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("Drag any gauge or label on the canvas • Snaps to center")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("font-size:11px;color:#94a3b8;background:transparent")
        left_col.addWidget(hint)
        body.addLayout(left_col)

        ctrl = QVBoxLayout()
        sub_btn_qss = "QPushButton{background:#334155;color:#f8fafc;border:1px solid #475569;border-radius:6px;padding:6px 10px;font-weight:bold}QPushButton:hover{background:#475569;border-color:#38bdf8}"
        bg_r1 = QHBoxLayout()
        bgl = QLabel("Background"); bgl.setFixedWidth(78); bgl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.bg_mode_cb = QComboBox()
        self.bg_mode_cb.addItems(["Solid Color", "Gradient", "Custom Wallpaper Image"])
        self.bg_mode_cb.setCurrentIndex({"solid": 0, "gradient": 1, "image": 2}.get(self.cur_theme.get("bg_mode", "solid"), 0))
        self.bg_mode_cb.setFixedWidth(225)
        self.bg_mode_cb.currentIndexChanged.connect(self._on_bg_mode_changed)
        bg_r1.addWidget(bgl); bg_r1.addWidget(self.bg_mode_cb); bg_r1.addStretch(1); ctrl.addLayout(bg_r1)

        self._theme_col_btns = {}
        bg_r2 = QHBoxLayout()
        for lbl, fld in (("Color 1", "bg_color1"), ("Color 2", "bg_color2")):
            b = QPushButton(lbl); b.clicked.connect(lambda _=False, f=fld: self._pick_theme_color(f)); bg_r2.addWidget(b); self._theme_col_btns[fld] = b
        self.img_b = QPushButton("Pick Image..."); self.img_b.clicked.connect(self._pick_bg_image); bg_r2.addWidget(self.img_b)
        ctrl.addLayout(bg_r2)

        rg_r1 = QHBoxLayout()
        rgl = QLabel("Outer Ring"); rgl.setFixedWidth(78); rgl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.ring_cb = QComboBox()
        self.ring_cb.addItems(["Dual CPU/GPU Arcs", "Full 360° Ring", "Minimal Ticks", "None"])
        self.ring_cb.setCurrentIndex({"dual_arcs": 0, "full_ring": 1, "minimal_ticks": 2, "none": 3}.get(self.cur_theme.get("ring_style", "dual_arcs"), 0))
        self.ring_cb.setFixedWidth(185)
        self.ring_cb.currentIndexChanged.connect(self._on_ring_changed)
        rg_r1.addWidget(rgl); rg_r1.addWidget(self.ring_cb); rg_r1.addStretch(1); ctrl.addLayout(rg_r1)

        rg_r2 = QHBoxLayout()
        for lbl, fld in (("Left Arc Color", "ring_left_color"), ("Right Arc Color", "ring_right_color")):
            b = QPushButton(lbl); b.clicked.connect(lambda _=False, f=fld: self._pick_theme_color(f)); rg_r2.addWidget(b); self._theme_col_btns[fld] = b
        self.div_chk = QCheckBox("Dividers"); self.div_chk.setChecked(bool(self.cur_theme.get("show_dividers", True)))
        self.div_chk.toggled.connect(self._on_div_toggled); rg_r2.addWidget(self.div_chk)
        ctrl.addLayout(rg_r2)

        el_r1 = QHBoxLayout()
        ell = QLabel("Element"); ell.setFixedWidth(78); ell.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.el_cb = QComboBox()
        self._el_keys = list(self.cur_theme["elements"].keys())
        self.el_cb.addItems([self.cur_theme["elements"][k]["label"] for k in self._el_keys])
        self.el_cb.setFixedWidth(165)
        self.el_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        self.el_vis_chk = QCheckBox("Visible"); self.el_vis_chk.setChecked(True); self.el_vis_chk.toggled.connect(self._on_el_vis_toggled)
        el_r1.addWidget(ell); el_r1.addWidget(self.el_cb); el_r1.addStretch(1); el_r1.addWidget(self.el_vis_chk); ctrl.addLayout(el_r1)

        el_r2 = QHBoxLayout()
        txl = QLabel("Text"); txl.setFixedWidth(78); txl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.el_text_ed = QLineEdit(); self.el_text_ed.textEdited.connect(self._on_el_text_edited)
        self.el_col_btn = QPushButton("Text Color"); self.el_col_btn.clicked.connect(self._pick_el_color)
        el_r2.addWidget(txl); el_r2.addWidget(self.el_text_ed, 1); el_r2.addWidget(self.el_col_btn); ctrl.addLayout(el_r2)

        el_adj = QHBoxLayout()
        lbl_col = QVBoxLayout(); lbl_col.setSpacing(8)
        el_labels = [self.cur_theme["elements"][k]["label"] for k in self._el_keys]
        self.el_font_cb = QComboBox(); self.el_font_cb.setFixedWidth(130); self.el_font_cb.setFixedHeight(32)
        self.el_font_cb.addItems(el_labels); self.el_font_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        self.el_pos_cb = QComboBox(); self.el_pos_cb.setFixedWidth(130); self.el_pos_cb.setFixedHeight(32)
        self.el_pos_cb.addItems(el_labels); self.el_pos_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        lbl_col.addWidget(self.el_font_cb); lbl_col.addWidget(self.el_pos_cb)

        btn_col = QVBoxLayout(); btn_col.setSpacing(8)
        pt_row = QHBoxLayout(); pt_row.addStretch(1)
        pt_qss = "background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px"
        self.el_font_minus_btn = QPushButton("−"); self.el_font_minus_btn.setFixedSize(36, 32); self.el_font_minus_btn.setStyleSheet(pt_qss)
        self.el_font_minus_btn.clicked.connect(lambda: self._step_selected_el_size(-2))
        self.el_sz_lbl = QLabel("24 pt"); self.el_sz_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.el_sz_lbl.setFixedWidth(54)
        self.el_sz_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#38bdf8;background:transparent")
        self.el_font_plus_btn = QPushButton("+"); self.el_font_plus_btn.setFixedSize(36, 32); self.el_font_plus_btn.setStyleSheet(pt_qss)
        self.el_font_plus_btn.clicked.connect(lambda: self._step_selected_el_size(2))
        pt_row.addWidget(self.el_font_minus_btn); pt_row.addWidget(self.el_sz_lbl); pt_row.addWidget(self.el_font_plus_btn); pt_row.addStretch(1)

        pos_row = QHBoxLayout(); pos_row.addSpacing(61)
        pos_qss = "background:#334155;color:#f8fafc;font-size:15px;padding:0px"
        for sym, dx, dy in (("◀", -4, 0), ("▶", 4, 0), ("▲", 0, -4), ("▼", 0, 4)):
            b = QPushButton(sym); b.setFixedSize(34, 32); b.setStyleSheet(pos_qss)
            b.clicked.connect(lambda _=False, x=dx, y=dy: self._nudge_selected_el(x, y))
            pos_row.addWidget(b)
        self.el_pos_lbl = QLabel("140, 120"); self.el_pos_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.el_pos_lbl.setFixedWidth(58)
        self.el_pos_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:transparent")
        pos_row.addWidget(self.el_pos_lbl); pos_row.addStretch(1)

        btn_col.addLayout(pt_row); btn_col.addLayout(pos_row)
        r_lbl_col = QVBoxLayout(); r_lbl_col.setSpacing(8)
        self._ensure_extra_elements()
        extra_labels = [self.cur_theme["elements"][k]["label"] for k in EXTRA_TELEM_KEYS if k in self.cur_theme["elements"]]
        self.el_extra_top_cb = QComboBox(); self.el_extra_top_cb.setFixedWidth(130); self.el_extra_top_cb.setFixedHeight(32)
        self.el_extra_top_cb.addItems(extra_labels); self.el_extra_top_cb.currentIndexChanged.connect(self._on_extra_combo_changed)
        self.el_extra_bot_cb = QComboBox(); self.el_extra_bot_cb.setFixedWidth(130); self.el_extra_bot_cb.setFixedHeight(32)
        self.el_extra_bot_cb.addItems(extra_labels); self.el_extra_bot_cb.currentIndexChanged.connect(self._on_extra_combo_changed)
        r_lbl_col.addWidget(self.el_extra_top_cb); r_lbl_col.addWidget(self.el_extra_bot_cb)
        el_adj.addLayout(lbl_col); el_adj.addSpacing(12); el_adj.addLayout(btn_col); el_adj.addSpacing(56); el_adj.addLayout(r_lbl_col); el_adj.addStretch(1)
        ctrl.addLayout(el_adj)

        sv_r = QHBoxLayout()
        self.saved_cb = QComboBox(); self._reload_saved_themes_list()
        load_b = QPushButton("Load"); load_b.setStyleSheet(sub_btn_qss); load_b.clicked.connect(self._load_selected_saved_theme)
        save_b = QPushButton("Save Theme As..."); save_b.setStyleSheet("QPushButton{background:#0284c7;color:#fff;border:1px solid #38bdf8;border-radius:6px;padding:6px 10px;font-weight:bold}QPushButton:hover{background:#0369a1}"); save_b.clicked.connect(self._save_theme_as)
        del_b = QPushButton("Delete"); del_b.setStyleSheet("QPushButton{background:#dc2626;color:#fff;border:1px solid #f87171;border-radius:6px;padding:6px 10px;font-weight:bold}QPushButton:hover{background:#b91c1c}"); del_b.clicked.connect(self._delete_selected_saved_theme)
        sv_r.addWidget(self.saved_cb, 1); sv_r.addWidget(load_b); sv_r.addWidget(save_b); sv_r.addWidget(del_b); ctrl.addLayout(sv_r)

        ap_r = QHBoxLayout()
        ah2 = QPushButton("Apply 480×480 AIO"); ah2.setStyleSheet("background:#16a34a;color:#fff;font-weight:bold;padding:8px"); ah2.clicked.connect(self._apply_to_h2)
        atl = QPushButton("Apply 400×400 TL"); atl.setStyleSheet("background:#7c3aed;color:#fff;font-weight:bold;padding:8px"); atl.clicked.connect(self._apply_to_tl)
        ap_r.addWidget(ah2, 1); ap_r.addWidget(atl, 1); ctrl.addLayout(ap_r)

        ctrl.addStretch(1); body.addLayout(ctrl, 1); v.addLayout(body); lay.addWidget(box)
        self._sync_theme_color_btns()
        self._sync_el_controls("cpu_val")

    @staticmethod
    def _tint_btn(btn: QPushButton, rgb):
        r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
        hx = f"#{r:02x}{g:02x}{b:02x}"
        fg = "#0f172a" if (r * 0.299 + g * 0.587 + b * 0.114) > 150 else "#f8fafc"
        btn.setStyleSheet(f"QPushButton{{background:{hx};color:{fg};border:1px solid #94a3b8;border-radius:6px;padding:6px 10px;font-weight:bold}}QPushButton:hover{{border-color:#38bdf8}}")

    def _sync_theme_color_btns(self):
        defaults = {"bg_color1": (15, 23, 42), "bg_color2": (30, 41, 59), "ring_left_color": (0, 180, 255), "ring_right_color": (168, 85, 247)}
        for fld, btn in getattr(self, "_theme_col_btns", {}).items():
            self._tint_btn(btn, self.cur_theme.get(fld, defaults[fld]))
        if hasattr(self, "img_b"):
            has_img = bool(self.cur_theme.get("bg_image")) and self.cur_theme.get("bg_mode") == "image"
            bg_hex = "#16a34a" if has_img else "#7c3aed"
            self.img_b.setStyleSheet(f"QPushButton{{background:{bg_hex};color:#fff;border:1px solid #94a3b8;border-radius:6px;padding:6px 10px;font-weight:bold}}QPushButton:hover{{border-color:#38bdf8}}")

    def _persist_draft(self):
        self.suite.state["theme_designer_draft"] = copy.deepcopy(self.cur_theme)
        from main import save_state
        save_state(self.suite.state)

    def _on_shape_changed(self, idx: int):
        self.cur_theme["canvas_shape"] = "square" if idx == 1 else "round"
        self.canvas.update()
        self._persist_draft()

    def _on_screen_changed(self, idx: int):
        new_sz, old_sz = (480 if idx == 0 else 400), int(self.cur_theme.get("size", 480))
        if new_sz != old_sz:
            self.cur_theme = self._scaled_copy(new_sz)
            self.canvas.set_theme(self.cur_theme); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()

    def _on_template_selected(self, name: str):
        if name in BUILTIN_TEMPLATES:
            self.cur_theme = BUILTIN_TEMPLATES[name](480 if self.screen_cb.currentIndex() == 0 else 400)
            self.canvas.set_theme(self.cur_theme); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()

    def _on_bg_mode_changed(self, idx: int):
        self.cur_theme["bg_mode"] = ("solid", "gradient", "image")[idx]; self._sync_theme_color_btns(); self.canvas.update(); self._persist_draft()

    def _pick_theme_color(self, field: str):
        col = QColorDialog.getColor(QColor(*self.cur_theme.get(field, [15, 23, 42])), self, f"Pick {field}")
        if col.isValid():
            self.cur_theme[field] = [col.red(), col.green(), col.blue()]; self._sync_theme_color_btns(); self.canvas.update(); self._persist_draft()

    def _pick_bg_image(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Select Wallpaper Image", str(pathlib.Path.home()), "Images (*.png *.jpg *.jpeg *.webp)")
        if fn:
            self.cur_theme["bg_image"] = fn; self.cur_theme["bg_mode"] = "image"; self.bg_mode_cb.setCurrentIndex(2); self._sync_theme_color_btns(); self.canvas.update(); self._persist_draft()

    def _on_ring_changed(self, idx: int):
        self.cur_theme["ring_style"] = ("dual_arcs", "full_ring", "minimal_ticks", "none")[idx]; self.canvas.update(); self._persist_draft()

    def _on_div_toggled(self, chk: bool):
        self.cur_theme["show_dividers"] = bool(chk); self.canvas.update(); self._persist_draft()

    def _ensure_extra_elements(self):
        base = default_theme(int(self.cur_theme.get("size", 480)))["elements"]
        els = self.cur_theme.setdefault("elements", {})
        for k, v in base.items():
            if k not in els: els[k] = copy.deepcopy(v)
    def _on_el_combo_changed(self, idx: int):
        if 0 <= idx < len(self._el_keys):
            self._ensure_extra_elements()
            self.canvas.selected_key = self._el_keys[idx]; self.canvas.update(); self._sync_el_controls(self.canvas.selected_key)
    def _on_extra_combo_changed(self, idx: int):
        avail = [k for k in EXTRA_TELEM_KEYS if k in default_theme(480)["elements"]]
        if 0 <= idx < len(avail):
            self._ensure_extra_elements(); k = avail[idx]
            self.cur_theme["elements"][k]["visible"] = True; self.canvas.selected_key = k
            self._sync_el_controls(k); self.canvas.update(); self._persist_draft()

    def _sync_el_controls(self, key: str):
        if key not in self.cur_theme.get("elements", {}): return
        if key in self._el_keys:
            idx = self._el_keys.index(key)
            for cb in (self.el_cb, getattr(self, "el_font_cb", None), getattr(self, "el_pos_cb", None)):
                if cb is not None:
                    cb.blockSignals(True); cb.setCurrentIndex(idx); cb.blockSignals(False)
        avail = [k for k in EXTRA_TELEM_KEYS if k in default_theme(480)["elements"]]
        if key in avail:
            eidx = avail.index(key)
            for cb in (getattr(self, "el_extra_top_cb", None), getattr(self, "el_extra_bot_cb", None)):
                if cb is not None: cb.blockSignals(True); cb.setCurrentIndex(eidx); cb.blockSignals(False)
        el = self.cur_theme["elements"][key]
        self.el_vis_chk.blockSignals(True); self.el_vis_chk.setChecked(bool(el.get("visible", True))); self.el_vis_chk.blockSignals(False)
        self.el_text_ed.blockSignals(True); self.el_text_ed.setText(str(el.get("text", ""))); self.el_text_ed.blockSignals(False)
        if hasattr(self, "el_col_btn"): self._tint_btn(self.el_col_btn, el.get("color", [248, 250, 252]))
        self.el_sz_lbl.setText(f"{int(el.get('size', 22))} pt")
        if hasattr(self, "el_pos_lbl"):
            self.el_pos_lbl.setText(f"{int(el.get('x', 0))}, {int(el.get('y', 0))}")

    def _on_el_vis_toggled(self, chk: bool):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]: self.cur_theme["elements"][k]["visible"] = bool(chk); self.canvas.update(); self._persist_draft()

    def _on_el_text_edited(self, txt: str):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]: self.cur_theme["elements"][k]["text"] = txt; self.canvas.update(); self._persist_draft()

    def _pick_el_color(self):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            col = QColorDialog.getColor(QColor(*self.cur_theme["elements"][k].get("color", [248, 250, 252])), self, "Pick Text Color")
            if col.isValid(): self.cur_theme["elements"][k]["color"] = [col.red(), col.green(), col.blue()]; self._tint_btn(self.el_col_btn, self.cur_theme["elements"][k]["color"]); self.canvas.update(); self._persist_draft()

    def _nudge_selected_el(self, dx: int, dy: int):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            sz = int(self.cur_theme.get("size", 480))
            el = self.cur_theme["elements"][k]
            el["x"] = max(12, min(sz - 12, int(el.get("x", 0)) + dx))
            el["y"] = max(12, min(sz - 12, int(el.get("y", 0)) + dy))
            self._sync_el_controls(k); self.canvas.update(); self._persist_draft()

    def _step_selected_el_size(self, delta: int):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            el = self.cur_theme["elements"][k]
            el["size"] = max(10, min(88, int(el.get("size", 22)) + delta))
            self._sync_el_controls(k); self.canvas.update(); self._persist_draft()

    def _reload_saved_themes_list(self):
        self.saved_cb.clear()
        files = sorted(THEMES_DIR.glob("*.json"))
        self.saved_cb.addItems([f.stem for f in files] if files else ["(No saved themes yet)"])

    def _save_theme_as(self):
        name, ok = QInputDialog.getText(self, "Save Custom Theme", "Theme Name:", text=self.cur_theme.get("name", "My Custom Theme"))
        if ok and name.strip():
            safe = "".join(c if (c.isalnum() or c in " -_") else "_" for c in name.strip()).strip()
            self.cur_theme["name"] = safe
            (THEMES_DIR / f"{safe}.json").write_text(json.dumps(self.cur_theme, indent=2))
            self._reload_saved_themes_list(); self.saved_cb.setCurrentText(safe); self.suite.show_status(f"Saved custom theme '{safe}' ✓")

    def _load_selected_saved_theme(self):
        fp = THEMES_DIR / f"{self.saved_cb.currentText()}.json"
        if fp.exists():
            self.cur_theme = json.loads(fp.read_text())
            self.screen_cb.blockSignals(True); self.screen_cb.setCurrentIndex(0 if int(self.cur_theme.get("size", 480)) == 480 else 1); self.screen_cb.blockSignals(False); self.shape_cb.blockSignals(True); self.shape_cb.setCurrentIndex(1 if self.cur_theme.get("canvas_shape", "round") == "square" else 0); self.shape_cb.blockSignals(False)
            self.canvas.set_theme(self.cur_theme); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()
            self.suite.show_status(f"Loaded custom theme '{fp.stem}' ✓")

    def _delete_selected_saved_theme(self):
        name = self.saved_cb.currentText()
        fp = THEMES_DIR / f"{name}.json"
        if fp.exists():
            ans = QMessageBox.question(
                self,
                "Delete Custom Theme",
                f"Delete saved theme '{name}'?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans == QMessageBox.StandardButton.Yes:
                fp.unlink()
                self._reload_saved_themes_list()
                self.suite.show_status(f"Deleted custom theme '{name}' ✓")

    def _scaled_copy(self, target_sz: int) -> dict:
        th = copy.deepcopy(self.cur_theme)
        src_sz = int(th.get("size", 480))
        if src_sz != target_sz:
            sc = target_sz / float(src_sz)
            th["size"] = target_sz; th["ring_width"] = max(4, int(round(th.get("ring_width", 14) * sc)))
            for el in th.get("elements", {}).values():
                el["x"] = int(round(el.get("x", 0) * sc)); el["y"] = int(round(el.get("y", 0) * sc)); el["size"] = max(10, int(round(el.get("size", 20) * sc)))
        return th

    def _apply_to_h2(self):
        self.suite.state["h2_custom_theme"] = self._scaled_copy(480); self.suite.state["h2_lcd_mode"] = "custom_theme"
        from main import save_state; save_state(self.suite.state)
        self.suite.push_h2_frame(); self.suite.show_status("Applied Custom Theme live to HydroShift II 480×480 LCD ✓")

    def _apply_to_tl(self):
        idx = self.suite.active_lcd_cb.currentIndex() if hasattr(self.suite, "active_lcd_cb") else 0
        self.suite.state.setdefault("tl_custom_themes", {})[str(idx)] = self._scaled_copy(400)
        self.suite._fan_lcd_cfg(idx)["mode"] = "custom_theme"
        from main import save_state; save_state(self.suite.state)
        self.suite.push_lcd_frame(idx); self.suite.show_status(f"Applied Custom Theme live to TL Fan {idx + 1} (400×400 LCD) ✓")
