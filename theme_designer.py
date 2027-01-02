from gauge_needles import draw_special_gauge, GAUGE_STYLE_KEYS
#!/usr/bin/env python3
import copy, datetime, io, json, math, os, pathlib, subprocess, time
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from PyQt6.QtCore import Qt, QPointF, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QFrame, QSlider, QFileDialog, QGroupBox,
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
        "canvas_shape": "square" if int(size) >= 480 else "round",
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
            "ram_freq": {"label": "MB RAM Freq", "text": "MEM {ram_freq}", "x": cx, "y": int(round(292 * s)), "size": max(10, int(round(18 * s))), "color": list((94, 234, 212)), "visible": False},
            "cpu_load": {"label": "CPU Load %", "text": "CPU {cpu_load}", "x": int(round(145 * s)), "y": int(round(98 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "gpu_load": {"label": "GPU Load %", "text": "GPU {gpu_load}", "x": int(round(335 * s)), "y": int(round(98 * s)), "size": max(10, int(round(18 * s))), "color": list((192, 132, 252)), "visible": False},
            "vram_used": {"label": "VRAM Used", "text": "VRAM {vram_used}", "x": int(round(335 * s)), "y": int(round(338 * s)), "size": max(10, int(round(18 * s))), "color": list((244, 114, 182)), "visible": False},
            "vram_freq": {"label": "VRAM Freq", "text": "VMEM {vram_freq}", "x": int(round(335 * s)), "y": int(round(260 * s)), "size": max(10, int(round(18 * s))), "color": list((244, 114, 182)), "visible": False},
            "cpu_power": {"label": "CPU Watts", "text": "CPU {cpu_power}", "x": int(round(145 * s)), "y": int(round(338 * s)), "size": max(10, int(round(18 * s))), "color": list((251, 191, 36)), "visible": False},
            "gpu_power": {"label": "GPU Watts", "text": "GPU {gpu_power}", "x": int(round(335 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((251, 146, 60)), "visible": False},
            "gpu_edge": {"label": "GPU Edge", "text": "EDGE {gpu_edge}", "x": int(round(335 * s)), "y": int(round(212 * s)), "size": max(10, int(round(18 * s))), "color": list((244, 114, 182)), "visible": False},
            "gpu_junc": {"label": "GPU Junc", "text": "JUNC {gpu_junc}", "x": int(round(335 * s)), "y": int(round(236 * s)), "size": max(10, int(round(18 * s))), "color": list((251, 146, 60)), "visible": False},
            "ram_temp": {"label": "RAM MB °C", "text": "RAM {ram_temp}", "x": int(round(150 * s)), "y": int(round(316 * s)), "size": max(10, int(round(18 * s))), "color": list((74, 222, 128)), "visible": False},
            "vram_temp": {"label": "VRAM °C", "text": "VRAM {vram_temp}", "x": int(round(335 * s)), "y": int(round(316 * s)), "size": max(10, int(round(18 * s))), "color": list((244, 114, 182)), "visible": False},
            "ssd1_temp": {"label": "SSD 1 °C", "text": "SSD1 {ssd1_temp}", "x": int(round(160 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "ssd2_temp": {"label": "SSD 2 °C", "text": "SSD2 {ssd2_temp}", "x": int(round(320 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "ssd3_temp": {"label": "SSD 3 °C", "text": "SSD3 {ssd3_temp}", "x": int(round(160 * s)), "y": int(round(388 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "ssd4_temp": {"label": "SSD 4 °C", "text": "SSD4 {ssd4_temp}", "x": int(round(320 * s)), "y": int(round(388 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "ssd_temp": {"label": "SSD °C", "text": "SSD {ssd_temp}", "x": int(round(240 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((56, 189, 248)), "visible": False},
            "swap_used": {"label": "Swap Used", "text": "SWAP {swap_used}", "x": int(round(145 * s)), "y": int(round(366 * s)), "size": max(10, int(round(18 * s))), "color": list((148, 163, 184)), "visible": False},
            "uptime": {"label": "Uptime", "text": "UP {uptime}", "x": cx, "y": int(round(408 * s)), "size": max(10, int(round(16 * s))), "color": list((148, 163, 184)), "visible": False},
        },
    }


def _cyber_reactor_pro(sz: int) -> dict:
    th = default_theme(sz)
    s = sz / 480.0
    th["name"] = "Cyber Reactor Pro"
    th["bg_mode"] = "gradient"
    th["bg_color1"] = list((11, 18, 40))
    th["bg_color2"] = list((30, 16, 56))
    th["ring_style"] = "dual_arcs"
    th["ring_left_color"] = list((34, 211, 238))
    th["ring_right_color"] = list((232, 121, 249))
    th["divider_color"] = list((67, 56, 118))
    els = th["elements"]
    els["banner"] = {"label": "Title Banner", "text": "REACTOR OS", "x": int(round(240 * s)), "y": int(round(48 * s)), "size": max(11, int(round(16 * s))), "color": list((34, 211, 238)), "visible": True}
    els["cpu_lbl"]["color"] = list((103, 232, 249))
    els["gpu_lbl"]["color"] = list((240, 171, 252))
    els["pump"]["color"] = list((56, 189, 248))
    els["gpu_edge"]["visible"] = True; els["gpu_edge"]["x"] = int(round(326 * s)); els["gpu_edge"]["y"] = int(round(218 * s)); els["gpu_edge"]["color"] = list((244, 114, 182))
    els["cpu_power"]["visible"] = True; els["cpu_power"]["x"] = int(round(154 * s)); els["cpu_power"]["y"] = int(round(218 * s)); els["cpu_power"]["color"] = list((251, 191, 36))
    els["ram_temp"]["visible"] = True; els["ram_temp"]["x"] = int(round(156 * s)); els["ram_temp"]["y"] = int(round(344 * s)); els["ram_temp"]["color"] = list((74, 222, 128))
    els["ssd2_temp"]["visible"] = True; els["ssd2_temp"]["x"] = int(round(324 * s)); els["ssd2_temp"]["y"] = int(round(344 * s)); els["ssd2_temp"]["color"] = list((56, 189, 248))
    return th

BUILTIN_TEMPLATES = {
    "Cyber Neon": lambda sz: default_theme(sz),
    "Cyber Reactor Pro": _cyber_reactor_pro,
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
    "Analog Clock (12h)": lambda sz: {
        **default_theme(sz),
        "name": "Analog Clock (12h)",
        "bg_mode": "solid",
        "bg_color1": list((11, 15, 25)),
        "ring_style": "analog_clock_dark",
        "tick_color": list((56, 189, 248)),
        "tick_len": 32,
        "tick_width": 5,
        "show_dividers": False,
        "clock_mode": "12h_both",
        "elements": {k: {**v, "visible": False} for k, v in default_theme(sz)["elements"].items()},
    },
    "Digital Clock (UTC)": lambda sz: {
        **default_theme(sz),
        "name": "Digital Clock (UTC)",
        "bg_mode": "gradient",
        "bg_color1": list((10, 16, 30)),
        "bg_color2": list((22, 34, 58)),
        "ring_style": "minimal_ticks",
        "tick_color": list((56, 189, 248)),
        "tick_len": 12,
        "tick_width": 3,
        "show_dividers": False,
        "clock_mode": "utc_both",
        "elements": {
            **{k: {**v, "visible": False} for k, v in default_theme(sz)["elements"].items()},
            "clock": {
                **default_theme(sz)["elements"]["clock"],
                "visible": True,
                "x": sz // 2,
                "y": sz // 2,
                "size": max(36, int(round(62 * (sz / 480.0)))),
                "color": list((248, 250, 252)),
            },
        },
    },
}


_TELEM_CACHE = {"ts": 0.0, "data": {}, "ram_freq": None, "rapl_prev": None, "stat_prev": None}
LEFT_EL_KEYS = ["banner", "cpu_lbl", "cpu_val", "cpu_load", "gpu_lbl", "gpu_val", "gpu_edge", "gpu_junc", "gpu_load", "pump", "liquid", "clock", "ssd1_temp", "ssd2_temp", "ssd3_temp", "ssd4_temp", "uptime"]
EXTRA_TELEM_KEYS = ["coolant_extra", "cpu_freq", "gpu_freq", "ram_used", "ram_avail", "ram_freq", "ram_temp", "vram_used", "vram_freq", "vram_temp", "ssd_temp", "cpu_power", "gpu_power", "swap_used"]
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
    d = {"{cpu_freq}": "-- GHz", "{gpu_freq}": "-- MHz", "{ram_used}": "-- GB", "{ram_avail}": "-- GB", "{ram_freq}": _detect_ram_freq(), "{cpu_load}": "--%", "{gpu_load}": "--%", "{vram_used}": "-- GB", "{vram_freq}": "-- MHz", "{cpu_power}": "-- W", "{gpu_power}": "-- W", "{gpu_edge}": "--°", "{gpu_junc}": "--°", "{ram_temp}": "--°", "{vram_temp}": "--°", "{ssd1_temp}": "--°", "{ssd2_temp}": "--°", "{ssd3_temp}": "--°", "{ssd4_temp}": "--°", "{ssd1_full}": "--", "{ssd2_full}": "--", "{ssd3_full}": "--", "{ssd4_full}": "--", "{ssd_temp}": "--°", "{ssd_all}": "--", "{swap_used}": "-- GB", "{uptime}": "--"}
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
    cpu_pct_val = 0.0
    try:
        parts = [int(x) for x in pathlib.Path("/proc/stat").read_text().splitlines()[0].split()[1:8]]
        tot_j, idle_j = sum(parts), parts[3] + parts[4]
        sp = _TELEM_CACHE["stat_prev"]
        _TELEM_CACHE["stat_prev"] = (tot_j, idle_j)
        if sp and tot_j > sp[0]:
            cpu_pct_val = max(0.0, min(100.0, (1.0 - (idle_j - sp[1]) / (tot_j - sp[0])) * 100.0))
        else:
            la = float(pathlib.Path("/proc/loadavg").read_text().split()[0])
            cpu_pct_val = min(100.0, (la / max(1, os.cpu_count() or 1)) * 100.0)
        d["{cpu_load}"] = f"{cpu_pct_val:.0f}%"
    except Exception: pass
    try:
        up_s = int(float(pathlib.Path("/proc/uptime").read_text().split()[0])); hrs, rem = divmod(up_s, 3600)
        d["{uptime}"] = f"{hrs}h {rem // 60:02d}m"
    except Exception: pass
    try:
        dimms = []
        for hw in pathlib.Path("/sys/class/hwmon").glob("hwmon*"):
            nm = (hw / "name").read_text().strip() if (hw / "name").exists() else ""
            if nm in ("spd5118", "jc42") and (hw / "temp1_input").exists():
                mc = int((hw / "temp1_input").read_text().strip())
                if 5000 <= mc <= 120000:
                    dimms.append(mc / 1000.0)
        if dimms:
            d["{ram_temp}"] = f"{sum(dimms) / len(dimms):.0f}°"
        slot_map = {}
        unmapped = []
        root_to_slot = {"0000:00:01.2": 1, "0000:00:01.3": 1, "0000:00:01.4": 2, "0000:00:02.1": 3, "0000:00:02.2": 4, "0000:00:02.4": 4}
        for hw in sorted(pathlib.Path("/sys/class/hwmon").glob("hwmon*")):
            nm = (hw / "name").read_text().strip() if (hw / "name").exists() else ""
            if nm == "nvme" and (hw / "temp1_input").exists():
                mc = int((hw / "temp1_input").read_text().strip())
                if 5000 <= mc <= 120000:
                    val_c = mc / 1000.0
                    rp = str((hw / "device" / "device").resolve())
                    slot = next((s for r, s in root_to_slot.items() if f"/{r}/" in rp), None)
                    if slot and slot not in slot_map:
                        slot_map[slot] = val_c
                    else:
                        unmapped.append(val_c)
        for val_c in unmapped:
            for s in (1, 2, 3, 4):
                if s not in slot_map:
                    slot_map[s] = val_c
                    break
        for s in (1, 2, 3, 4):
            if s in slot_map:
                d[f"{{ssd{s}_temp}}"] = f"{slot_map[s]:.0f}°"
                d[f"{{ssd{s}_full}}"] = f"{slot_map[s]:.1f} °C"
        nvmes = []
        for hw in sorted(pathlib.Path("/sys/class/hwmon").glob("hwmon*")):
            nm = (hw / "name").read_text().strip() if (hw / "name").exists() else ""
            if nm == "nvme" and (hw / "temp1_input").exists():
                mc = int((hw / "temp1_input").read_text().strip())
                if 5000 <= mc <= 120000:
                    nvmes.append(mc / 1000.0)
        if nvmes:
            d["{ssd_temp}"] = f"{max(nvmes):.0f}°"
            d["{ssd_all}"] = " / ".join(f"{t:.1f} °C" for t in nvmes)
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
            if (card / "pp_dpm_mclk").exists():
                for ln in (card / "pp_dpm_mclk").read_text().splitlines():
                    if "*" in ln:
                        mhz = "".join(c for c in ln.split(":")[1] if c.isdigit())
                        if mhz: d["{vram_freq}"] = f"{mhz} MHz"
            for hw in card.glob("hwmon/hwmon*"):
                pwr_p = hw / "power1_average"
                if pwr_p.exists():
                    uw = int(pwr_p.read_text().strip())
                    if uw > 0: d["{gpu_power}"] = f"{uw / 1_000_000.0:.0f} W"
                for t_in in sorted(hw.glob("temp*_input")):
                    lbl_f = t_in.with_name(t_in.name.replace("_input", "_label"))
                    lbl_t = lbl_f.read_text().strip().lower() if lbl_f.exists() else ""
                    mc = int(t_in.read_text().strip())
                    if mc > 0:
                        if lbl_t == "edge" or (not lbl_t and t_in.name == "temp1_input"):
                            d["{gpu_edge}"] = f"{mc / 1000.0:.0f}°"
                        elif lbl_t == "junction" or (not lbl_t and t_in.name == "temp2_input"):
                            d["{gpu_junc}"] = f"{mc / 1000.0:.0f}°"
                        elif lbl_t == "mem":
                            d["{vram_temp}"] = f"{mc / 1000.0:.0f}°"
        except Exception: pass
    if d["{gpu_freq}"] == "-- MHz":
        try:
            out = subprocess.check_output(["nvidia-smi", "--query-gpu=clocks.gr,clocks.mem,utilization.gpu,memory.used,power.draw", "--format=csv,noheader,nounits"], stderr=subprocess.DEVNULL, text=True, timeout=0.8).strip()
            if out:
                gclk, mclk, gload, gmem, gpwr = [x.strip() for x in out.split(",")[:5]]
                d["{gpu_freq}"] = f"{gclk} MHz"; d["{vram_freq}"] = f"{mclk} MHz"; d["{gpu_load}"] = f"{gload}%"; d["{vram_used}"] = f"{float(gmem) / 1024.0:.1f} GB"; d["{gpu_power}"] = f"{float(gpwr):.0f} W"
        except Exception: pass
    got_hw_pwr = False
    try:
        for hw in pathlib.Path("/sys/class/hwmon").glob("hwmon*"):
            nm = (hw / "name").read_text().strip() if (hw / "name").exists() else ""
            if nm in ("zenergy", "amd_energy"):
                for p_in in sorted(hw.glob("power*_input")):
                    lbl_f = p_in.with_name(p_in.name.replace("_input", "_label"))
                    lbl_t = lbl_f.read_text().strip().lower() if lbl_f.exists() else ""
                    if "package" in lbl_t or "socket" in lbl_t or p_in.name == "power1_input":
                        uw = int(p_in.read_text().strip())
                        if uw > 0:
                            d["{cpu_power}"] = f"{uw / 1_000_000.0:.0f} W"
                            got_hw_pwr = True
                            break
            if got_hw_pwr:
                break
    except Exception: pass
    if not got_hw_pwr:
        try:
            rapl_p = pathlib.Path("/sys/class/powercap/intel-rapl:0/energy_uj")
            if rapl_p.exists():
                ej = int(rapl_p.read_text().strip()); prev = _TELEM_CACHE["rapl_prev"]; _TELEM_CACHE["rapl_prev"] = (now, ej)
                if prev and now > prev[0] and ej >= prev[1]:
                    watts = ((ej - prev[1]) / 1_000_000.0) / (now - prev[0])
                    if 0.5 <= watts <= 500.0:
                        d["{cpu_power}"] = f"{watts:.0f} W"
                        got_hw_pwr = True
        except Exception: pass
    if not got_hw_pwr:
        try:
            vcore_v = 1.05
            for lbl_p in pathlib.Path("/sys/class/hwmon").glob("hwmon*/in*_label"):
                if lbl_p.read_text().strip() == "CPU Vcore":
                    inp_p = lbl_p.with_name(lbl_p.name.replace("_label", "_input"))
                    if inp_p.exists():
                        mv = int(inp_p.read_text().strip())
                        if 400 <= mv <= 1800:
                            vcore_v = mv / 1000.0
                            break
            ghz = 3.5
            if d["{cpu_freq}"].endswith("GHz"):
                ghz = float(d["{cpu_freq}"].split()[0])
            phys_cores = max(2, (os.cpu_count() or 12) // 2)
            base_idle = 14.0 + phys_cores * 1.1
            dyn_w = phys_cores * (vcore_v ** 2) * ghz * (0.18 + 2.85 * ((cpu_pct_val / 100.0) ** 0.85))
            est_w = max(12.0, min(350.0, base_idle + dyn_w))
            d["{cpu_power}"] = f"{est_w:.0f} W"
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


_HAND_PNG_CACHE = {}
WATCH_HAND_STYLES = [
    ("Vector Hands (Built-In)", ""),
    ("Dauphine Silver", "dauphine_silver"),
    ("Breguet Blued", "breguet_blued"),
    ("Mercedes Gold", "mercedes_gold"),
    ("Sword Lume", "sword_lume"),
    ("Snowflake Tudor", "snowflake_tudor"),
    ("Alpha Rose Gold", "alpha_rose_gold"),
    ("Baton Platinum", "baton_platinum"),
    ("Cathedral Vintage", "cathedral_vintage"),
    ("Syringe Chrono", "syringe_chrono"),
    ("Lightning Milgauss", "lightning_milgauss"),
]

def _composite_png_hands(img: Image.Image, style_key: str, clock_mode: str = "12h_both") -> Image.Image:
    if not style_key:
        return img
    hdir = pathlib.Path(__file__).resolve().parent / "watch_hands"
    if not hdir.is_dir():
        return img
    sz = img.width
    now = datetime.datetime.now(datetime.timezone.utc) if clock_mode in ("utc_both", "utc_12h", "utc_24h") else datetime.datetime.now()
    sec_ang = (now.second + now.microsecond / 1_000_000.0) * 6.0
    min_ang = (now.minute + now.second / 60.0) * 6.0
    if clock_mode in ("24h_both", "24h_utc", "utc_24h"):
        hr_ang = ((now.hour % 24) + now.minute / 60.0) * 15.0
    else:
        hr_ang = ((now.hour % 12) + now.minute / 60.0) * 30.0
    base = img.convert("RGBA")
    for part, ang in (("hour", hr_ang), ("minute", min_ang), ("second", sec_ang)):
        ck = (style_key, part, sz)
        im_h = _HAND_PNG_CACHE.get(ck)
        if im_h is None:
            fp = hdir / f"{style_key}_{part}.png"
            if not fp.is_file():
                continue
            im_h = Image.open(fp).convert("RGBA")
            if im_h.size != (sz, sz):
                im_h = im_h.resize((sz, sz), Image.Resampling.LANCZOS)
            _HAND_PNG_CACHE[ck] = im_h
        rot_h = im_h.rotate(-ang, resample=Image.Resampling.BICUBIC, expand=False)
        base.alpha_composite(rot_h)
    return base.convert("RGB")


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
    elif ring_style in GAUGE_STYLE_KEYS and not (theme.get("hand_style") and ring_style == "analog_clock_hands_only"):
        _tm = theme.get("clock_mode", "12h_both")
        _atz = "utc" if _tm in ("utc_both", "utc_12h", "utc_24h") else ("24h" if _tm in ("24h_both", "24h_utc") else "12h")
        _num_pt = int(theme.get("dial_num_size", 20))
        _n_len = int(theme.get("needle_len", 85))
        _n_wid = int(theme.get("needle_width", 5))
        _n_col = tuple(int(v) for v in theme.get("needle_color", theme.get("tick_color", lc)))
        _t_col = tuple(int(v) for v in theme.get("tick_color", lc))
        _c_col = tuple(int(v) for v in theme.get("needle_center_color", [56, 189, 248]))
        draw_special_gauge(draw, sz, ring_style, pct=max(cpu_pct, gpu_pct), tick_len=int(theme.get("tick_len", 16)), tick_width=int(theme.get("tick_width", 4)), needle_color=_n_col, ring_color=lc, label_text=f"CPU {cpu_temp:.0f}°  GPU {gpu_temp:.0f}°", analog_tz=_atz, num_pt=_num_pt, needle_len_pct=_n_len, needle_w=_n_wid, tick_color=_t_col, center_color=_c_col, center_len_pct=int(theme.get("center_len", 85)), center_w=int(theme.get("center_width", 2)), peg_size=int(theme.get("peg_size", 12)), peg_ring_w=int(theme.get("peg_ring_w", 3)), peg_color=tuple(int(v) for v in theme.get("peg_color", theme.get("needle_color", lc))))
    elif ring_style == "minimal_ticks":
        cx = cy = sz // 2
        rad = sz // 2 - pad
        t_len = max(4, min(48, int(theme.get("tick_len", theme.get("tick_size", 12)))))
        t_w = max(1, min(16, int(theme.get("tick_width", 3))))
        tc_custom = theme.get("tick_color")
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            x1, y1 = cx + int((rad - t_len) * math.cos(a)), cy + int((rad - t_len) * math.sin(a))
            x2, y2 = cx + int(rad * math.cos(a)), cy + int(rad * math.sin(a))
            col_t = tuple(int(v) for v in tc_custom) if tc_custom else (lc if deg < 180 else rc)
            draw.line((x1, y1, x2, y2), fill=col_t, width=t_w)

    if theme.get("show_dividers", True):
        dc = tuple(int(v) for v in theme.get("divider_color", [45, 62, 88]))
        s = sz / 480.0
        draw.line((sz // 2, int(105 * s), sz // 2, int(222 * s)), fill=dc, width=2)
        draw.line((int(95 * s), int(236 * s), sz - int(95 * s), int(236 * s)), fill=dc, width=2)

    _cm = theme.get("clock_mode", "12h_both")
    _now_loc = datetime.datetime.now()
    _now_utc = datetime.datetime.now(datetime.timezone.utc)
    if _cm in ("utc_both", "12h_utc", "24h_utc"):
        now_s = _now_utc.strftime("%H:%M UTC")
    elif _cm in ("24h_both", "utc_24h"):
        now_s = _now_loc.strftime("%H:%M")
    else:
        now_s = _now_loc.strftime("%I:%M %p")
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

    if theme.get("hand_style"):
        img = _composite_png_hands(img, str(theme.get("hand_style", "")), str(theme.get("clock_mode", "12h_both")))
    if rotation:
        img = img.rotate(-int(rotation), expand=False)
    return img


def render_custom_theme_jpg(theme: dict, cpu_temp=44.0, gpu_temp=39.0, pump_rpm=2300, coolant_c=31.0, rotation=0) -> bytes:
    img = render_custom_theme_image(theme, cpu_temp=cpu_temp, gpu_temp=gpu_temp, pump_rpm=pump_rpm, coolant_c=coolant_c, rotation=rotation)
    data = b""
    for q in (86, 78, 70, 62, 54):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=q)
        data = buf.getvalue()
        if len(data) <= 64500:
            break
    return data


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
        _bp = max(0, min(100, int(getattr(self, "preview_brightness", self.theme.get("_preview_brightness", 100)))))
        if _bp < 100:
            pil_img = ImageEnhance.Brightness(pil_img).enhance(_bp / 100.0)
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
        self.canvas.preview_brightness = int(self.ts_br_sl.value()) if hasattr(self, "ts_br_sl") else int(self.cur_theme.get("_preview_brightness", 85)); self.canvas.set_theme(self.cur_theme); (self.canvas_bot.set_theme(self.cur_theme) if hasattr(self, "canvas_bot") else None)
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
        self.bg_mode_cb.setFixedWidth(145)
        self.bg_mode_cb.currentIndexChanged.connect(self._on_bg_mode_changed)
        wdl = QLabel("Watch Dial"); wdl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.watch_dial_cb = QComboBox()
        self._watch_dials = [
            ("None (Custom)", ""),
            ("Royal Geneva Gold", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "royal_geneva_gold.png")),
            ("Tourbillon Midnight", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "tourbillon_midnight.png")),
            ("Diver 300M Lume", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "diver_300m_lume.png")),
            ("Aviator Titanium", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "aviator_titanium.png")),
            ("Carrera Carbon", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "carrera_carbon.png")),
            ("Moonphase Silver", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "moonphase_silver.png")),
            ("Speedmaster Panda", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "speedmaster_panda.png")),
            ("Submariner Emerald", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "submariner_emerald.png")),
            ("Navitimer Slide-Rule", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "navitimer_sliderule.png")),
            ("Skeleton Tourbillon", str(pathlib.Path(__file__).resolve().parent / "watch_dials" / "skeleton_tourbillon.png")),
        ]
        self.watch_dial_cb.addItems([x[0] for x in self._watch_dials])
        cur_img = str(self.cur_theme.get("bg_image", ""))
        self.watch_dial_cb.setCurrentIndex(next((i for i, x in enumerate(self._watch_dials) if x[1] and x[1] == cur_img), 0))
        self.watch_dial_cb.currentIndexChanged.connect(self._on_watch_dial_selected)
        hsl = QLabel("Hands"); hsl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.hand_style_cb = QComboBox()
        self.hand_style_cb.setFixedWidth(155)
        self.hand_style_cb.addItems([x[0] for x in WATCH_HAND_STYLES])
        cur_hs = str(self.cur_theme.get("hand_style", ""))
        self.hand_style_cb.setCurrentIndex(next((i for i, x in enumerate(WATCH_HAND_STYLES) if x[1] == cur_hs), 0))
        self.hand_style_cb.currentIndexChanged.connect(self._on_hand_style_changed)
        bg_r1.addWidget(bgl); bg_r1.addWidget(self.bg_mode_cb); bg_r1.addSpacing(8); self.watch_dial_cb.setFixedWidth(148); bg_r1.addWidget(wdl); bg_r1.addWidget(self.watch_dial_cb); bg_r1.addSpacing(8); bg_r1.addWidget(hsl); bg_r1.addWidget(self.hand_style_cb); bg_r1.addStretch(1); ctrl.addLayout(bg_r1)

        self._theme_col_btns = {}
        bg_r2 = QHBoxLayout()
        for lbl, fld in (("Color 1", "bg_color1"), ("Color 2", "bg_color2")):
            b = QPushButton(lbl); b.clicked.connect(lambda _=False, f=fld: self._pick_theme_color(f)); bg_r2.addWidget(b); self._theme_col_btns[fld] = b
        self.img_b = QPushButton("Pick Image..."); self.img_b.clicked.connect(self._pick_bg_image); bg_r2.addWidget(self.img_b)
        ctrl.addLayout(bg_r2)

        rg_r1 = QHBoxLayout()
        rgl = QLabel("Outer Ring"); rgl.setFixedWidth(74); rgl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.ring_cb = QComboBox()
        self.ring_cb.addItems(["Dual CPU/GPU Arcs", "Full 360° Ring", "Minimal Ticks", "None", "Tachometer Needle", "Speedometer Needle", "Analog Clock (Obsidian)", "Analog Clock (Chrono)", "Analog Clock (Skeleton)"])
        self.ring_cb.setCurrentIndex({"dual_arcs": 0, "full_ring": 1, "minimal_ticks": 2, "none": 3, "tach_needle": 4, "speedo_needle": 5, "analog_clock_dark": 6, "analog_clock_chrono": 7, "analog_clock_skeleton": 8}.get(self.cur_theme.get("ring_style", "dual_arcs"), 0))
        self.ring_cb.setFixedWidth(148)
        self.ring_wrap = QFrame()
        self.ring_wrap.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:transparent}")
        _rwl = QHBoxLayout(self.ring_wrap); _rwl.setContentsMargins(0, 0, 0, 0); _rwl.addWidget(self.ring_cb)
        self.ring_cb.currentIndexChanged.connect(self._on_ring_changed)
        self.tk_l_min = QPushButton("-"); self.tk_l_min.setFixedSize(24, 26); self.tk_l_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tk_l_min.clicked.connect(lambda: self._step_tick_dim("tick_len", -2, 4, 48))
        self.tk_lbl = QLabel(f"H:{int(self.cur_theme.get('tick_len', 12))}"); self.tk_lbl.setFixedSize(42, 26); self.tk_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.tk_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:#1e293b;border:1px solid #334155;border-radius:5px")
        self.tk_l_pls = QPushButton("+"); self.tk_l_pls.setFixedSize(24, 26); self.tk_l_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tk_l_pls.clicked.connect(lambda: self._step_tick_dim("tick_len", 2, 4, 48))
        self.tk_w_min = QPushButton("-"); self.tk_w_min.setFixedSize(24, 26); self.tk_w_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tk_w_min.clicked.connect(lambda: self._step_tick_dim("tick_width", -1, 1, 16))
        self.tk_w_lbl = QLabel(f"W:{int(self.cur_theme.get('tick_width', 3))}"); self.tk_w_lbl.setFixedSize(40, 26); self.tk_w_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.tk_w_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:#1e293b;border:1px solid #334155;border-radius:5px")
        self.tk_w_pls = QPushButton("+"); self.tk_w_pls.setFixedSize(24, 26); self.tk_w_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tk_w_pls.clicked.connect(lambda: self._step_tick_dim("tick_width", 1, 1, 16))
        self.tk_col_b = QPushButton("Tick Color"); self.tk_col_b.setFixedWidth(98); self.tk_col_b.clicked.connect(self._pick_tick_color)
        self._theme_col_btns["tick_color"] = self.tk_col_b
        self.tk_h_box = QFrame()
        self.tk_h_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _hl = QHBoxLayout(self.tk_h_box); _hl.setContentsMargins(2, 1, 2, 1); _hl.setSpacing(2)
        for _w in (self.tk_l_min, self.tk_lbl, self.tk_l_pls): _hl.addWidget(_w)
        self.tk_w_box = QFrame()
        self.tk_w_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _wl = QHBoxLayout(self.tk_w_box); _wl.setContentsMargins(2, 1, 2, 1); _wl.setSpacing(2)
        for _w in (self.tk_w_min, self.tk_w_lbl, self.tk_w_pls): _wl.addWidget(_w)
        self.pg_min = QPushButton("-"); self.pg_min.setFixedSize(24, 26); self.pg_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.pg_min.clicked.connect(lambda: self._step_peg_size(-2))
        self.pg_lbl = QLabel(f"P:{int(self.cur_theme.get('peg_size', 12))}"); self.pg_lbl.setFixedSize(38, 26); self.pg_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.pg_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8")
        self.pg_pls = QPushButton("+"); self.pg_pls.setFixedSize(24, 26); self.pg_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.pg_pls.clicked.connect(lambda: self._step_peg_size(2))
        self.pg_box = QFrame()
        self.pg_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _pl = QHBoxLayout(self.pg_box); _pl.setContentsMargins(2, 1, 2, 1); _pl.setSpacing(2)
        for _w in (self.pg_min, self.pg_lbl, self.pg_pls): _pl.addWidget(_w)
        rg_r1.addWidget(rgl); rg_r1.addWidget(self.ring_wrap); rg_r1.addStretch(1); rg_r1.addWidget(self.tk_h_box); rg_r1.addStretch(1); rg_r1.addWidget(self.tk_w_box); rg_r1.addStretch(1); rg_r1.addWidget(self.tk_col_b); rg_r1.addStretch(1); rg_r1.addWidget(self.pg_box)
        ctrl.addLayout(rg_r1)

        rg_hands = QHBoxLayout()
        nhl = QLabel("Needles"); nhl.setFixedWidth(74); nhl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        _box_qss = "QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}"
        _btn_qss = "font-size:15px;font-weight:bold;padding:0px"
        _val_qss = "font-size:11px;font-weight:bold;color:#38bdf8"

        self.nd_l_min = QPushButton("-"); self.nd_l_min.setFixedSize(24, 26); self.nd_l_min.setStyleSheet(_btn_qss); self.nd_l_min.clicked.connect(lambda: self._step_needle_dim("needle_len", -5, 35, 120))
        self.nd_l_lbl = QLabel(f"L:{int(self.cur_theme.get('needle_len', 85))}%"); self.nd_l_lbl.setFixedSize(46, 26); self.nd_l_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.nd_l_lbl.setStyleSheet(_val_qss)
        self.nd_l_pls = QPushButton("+"); self.nd_l_pls.setFixedSize(24, 26); self.nd_l_pls.setStyleSheet(_btn_qss); self.nd_l_pls.clicked.connect(lambda: self._step_needle_dim("needle_len", 5, 35, 120))
        self.nd_l_box = QFrame(); self.nd_l_box.setStyleSheet(_box_qss)
        _nl = QHBoxLayout(self.nd_l_box); _nl.setContentsMargins(2, 1, 2, 1); _nl.setSpacing(2)
        for _w in (self.nd_l_min, self.nd_l_lbl, self.nd_l_pls): _nl.addWidget(_w)

        self.nd_w_min = QPushButton("-"); self.nd_w_min.setFixedSize(24, 26); self.nd_w_min.setStyleSheet(_btn_qss); self.nd_w_min.clicked.connect(lambda: self._step_needle_dim("needle_width", -1, 1, 18))
        self.nd_w_lbl = QLabel(f"W:{int(self.cur_theme.get('needle_width', 5))}"); self.nd_w_lbl.setFixedSize(38, 26); self.nd_w_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.nd_w_lbl.setStyleSheet(_val_qss)
        self.nd_w_pls = QPushButton("+"); self.nd_w_pls.setFixedSize(24, 26); self.nd_w_pls.setStyleSheet(_btn_qss); self.nd_w_pls.clicked.connect(lambda: self._step_needle_dim("needle_width", 1, 1, 18))
        self.nd_w_box = QFrame(); self.nd_w_box.setStyleSheet(_box_qss)
        _nw = QHBoxLayout(self.nd_w_box); _nw.setContentsMargins(2, 1, 2, 1); _nw.setSpacing(2)
        for _w in (self.nd_w_min, self.nd_w_lbl, self.nd_w_pls): _nw.addWidget(_w)

        self.nd_n_min = QPushButton("-"); self.nd_n_min.setFixedSize(24, 26); self.nd_n_min.setStyleSheet(_btn_qss); self.nd_n_min.clicked.connect(lambda: self._step_needle_dim("dial_num_size", -2, 10, 44))
        self.nd_n_lbl = QLabel(f"#{int(self.cur_theme.get('dial_num_size', 20))}"); self.nd_n_lbl.setFixedSize(38, 26); self.nd_n_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.nd_n_lbl.setStyleSheet(_val_qss)
        self.nd_n_pls = QPushButton("+"); self.nd_n_pls.setFixedSize(24, 26); self.nd_n_pls.setStyleSheet(_btn_qss); self.nd_n_pls.clicked.connect(lambda: self._step_needle_dim("dial_num_size", 2, 10, 44))
        self.nd_n_box = QFrame(); self.nd_n_box.setStyleSheet(_box_qss)
        _nn = QHBoxLayout(self.nd_n_box); _nn.setContentsMargins(2, 1, 2, 1); _nn.setSpacing(2)
        for _w in (self.nd_n_min, self.nd_n_lbl, self.nd_n_pls): _nn.addWidget(_w)

        self._needle_edit_target = "hand"
        self.nd_col_b = QPushButton("Hand Color"); self.nd_col_b.setFixedWidth(92); self.nd_col_b.clicked.connect(self._pick_needle_color)
        self._theme_col_btns["needle_color"] = self.nd_col_b
        self.nd_ctr_b = QPushButton("Center"); self.nd_ctr_b.setFixedWidth(64); self.nd_ctr_b.clicked.connect(self._pick_needle_center_color)
        self._theme_col_btns["needle_center_color"] = self.nd_ctr_b
        self.nd_peg_b = QPushButton("Peg"); self.nd_peg_b.setFixedWidth(54); self.nd_peg_b.clicked.connect(self._pick_needle_peg_color)
        self._theme_col_btns["peg_color"] = self.nd_peg_b
        rg_hands.addWidget(nhl); rg_hands.addWidget(self.nd_l_box); rg_hands.addSpacing(4); rg_hands.addWidget(self.nd_w_box); rg_hands.addSpacing(4); rg_hands.addWidget(self.nd_n_box); rg_hands.addStretch(1); rg_hands.addWidget(self.nd_col_b); rg_hands.addSpacing(4); rg_hands.addWidget(self.nd_ctr_b); rg_hands.addSpacing(4); rg_hands.addWidget(self.nd_peg_b); rg_hands.addStretch(1)
        ctrl.addLayout(rg_hands)

        rg_r2 = QHBoxLayout()
        for lbl, fld in (("Left Arc Color", "ring_left_color"), ("Right Arc Color", "ring_right_color")):
            b = QPushButton(lbl); b.clicked.connect(lambda _=False, f=fld: self._pick_theme_color(f)); rg_r2.addWidget(b); self._theme_col_btns[fld] = b
        self.div_chk = QCheckBox("Dividers"); self.div_chk.setChecked(bool(self.cur_theme.get("show_dividers", True)))
        self.div_chk.toggled.connect(self._on_div_toggled); rg_r2.addWidget(self.div_chk)
        self.clk_mode_cb = QComboBox()
        self._clk_modes = [
            ("12h Local (Both)", "12h_both"),
            ("24h Local (Both)", "24h_both"),
            ("UTC (Both)", "utc_both"),
            ("12h Analog / UTC Digital", "12h_utc"),
            ("24h Analog / UTC Digital", "24h_utc"),
            ("UTC Analog / 12h Digital", "utc_12h"),
            ("UTC Analog / 24h Digital", "utc_24h"),
        ]
        self.clk_mode_cb.addItems([x[0] for x in self._clk_modes])
        cur_cm = self.cur_theme.get("clock_mode", "12h_both")
        self.clk_mode_cb.setCurrentIndex(next((i for i, x in enumerate(self._clk_modes) if x[1] == cur_cm), 0))
        self.clk_mode_cb.currentIndexChanged.connect(self._on_clock_mode_changed)
        rg_r2.addWidget(self.clk_mode_cb)
        ctrl.addLayout(rg_r2)

        el_r1 = QHBoxLayout()
        ell = QLabel("Element"); ell.setFixedWidth(78); ell.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.el_cb = QComboBox()
        self._ensure_extra_elements()
        self._el_keys = [k for k in LEFT_EL_KEYS if k in self.cur_theme["elements"]]
        self.el_cb.addItems([self.cur_theme["elements"][k]["label"] for k in self._el_keys])
        self.el_cb.setFixedWidth(165)
        self.el_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        self.el_vis_chk = QCheckBox("Visible"); self.el_vis_chk.setChecked(True); self.el_vis_chk.toggled.connect(self._on_el_vis_toggled)
        brl = QLabel("Brightness"); brl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        cur_br = int(self.suite.state.get("h2_lcd_brightness", 85)) if int(self.cur_theme.get("size", 480)) >= 480 else int(self.suite.state.get("tl_lcd_brightness", 85))
        self.ts_br_sl = QSlider(Qt.Orientation.Horizontal); self.ts_br_sl.setRange(0, 100); self.ts_br_sl.setValue(cur_br)
        self.ts_br_lbl = QLabel(f"{cur_br}%"); self.ts_br_lbl.setFixedWidth(36); self.ts_br_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#38bdf8;background:transparent")
        self.ts_br_sl.valueChanged.connect(self._on_studio_brightness)
        el_r1.addWidget(ell); el_r1.addWidget(self.el_cb); el_r1.addSpacing(12); el_r1.addWidget(brl); el_r1.addWidget(self.ts_br_sl, 1); el_r1.addWidget(self.ts_br_lbl); ctrl.addLayout(el_r1)

        el_r2 = QHBoxLayout()
        txl = QLabel("Text"); txl.setFixedWidth(78); txl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.el_text_ed = QLineEdit(); self.el_text_ed.textEdited.connect(self._on_el_text_edited)
        self.el_col_btn = QPushButton("Text Color"); self.el_col_btn.clicked.connect(self._pick_el_color)
        self.el_text_ed.setFixedWidth(218); self.el_col_btn.setFixedWidth(110); el_r2.addWidget(txl); el_r2.addWidget(self.el_text_ed); el_r2.addSpacing(8); el_r2.addWidget(self.el_col_btn); el_r2.addStretch(1); ctrl.addLayout(el_r2)
        from PyQt6.QtCore import QTimer, QPoint
        def _align_col_over_plus():
            if self.el_font_plus_btn.isVisible() and self.el_col_btn.isVisible():
                plus_cx = self.el_font_plus_btn.mapTo(self, QPoint(self.el_font_plus_btn.width() // 2, 0)).x()
                col_cx = self.el_col_btn.mapTo(self, QPoint(self.el_col_btn.width() // 2, 0)).x()
                diff = plus_cx - col_cx
                if abs(diff) >= 2:
                    self.el_text_ed.setFixedWidth(max(120, self.el_text_ed.width() + diff))
        QTimer.singleShot(80, _align_col_over_plus)

        el_adj = QHBoxLayout()
        lbl_col = QVBoxLayout(); lbl_col.setSpacing(8)
        el_labels = [self.cur_theme["elements"][k]["label"] for k in self._el_keys]
        self.el_font_cb = QComboBox(); self.el_font_cb.setFixedWidth(130); self.el_font_cb.setFixedHeight(32)
        self.el_font_cb.addItems(el_labels); self.el_font_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        self.el_pos_cb = QComboBox(); self.el_pos_cb.setFixedWidth(130); self.el_pos_cb.setFixedHeight(32)
        self.el_pos_cb.addItems(el_labels); self.el_pos_cb.currentIndexChanged.connect(self._on_el_combo_changed)
        def _hdash(hex_col: str, width_px: int = 24):
            f = QFrame(); f.setFixedSize(width_px, 3); f.setStyleSheet(f"background:{hex_col};border-radius:1px;border:none"); return f
        lbl_col.addWidget(self.el_font_cb); lbl_col.addWidget(self.el_pos_cb)

        btn_col = QVBoxLayout(); btn_col.setSpacing(8)
        pt_row = QHBoxLayout(); pt_row.addSpacing(13)
        pt_qss = "background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px"
        self.el_font_minus_btn = QPushButton("−"); self.el_font_minus_btn.setFixedSize(36, 32); self.el_font_minus_btn.setStyleSheet(pt_qss)
        self.el_font_minus_btn.clicked.connect(lambda: self._step_selected_el_size(-2))
        self.el_sz_lbl = QLabel("24 pt"); self.el_sz_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.el_sz_lbl.setFixedWidth(54)
        self.el_sz_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#38bdf8;background:transparent")
        self.el_font_plus_btn = QPushButton("+"); self.el_font_plus_btn.setFixedSize(36, 32); self.el_font_plus_btn.setStyleSheet(pt_qss)
        self.el_font_plus_btn.clicked.connect(lambda: self._step_selected_el_size(2))
        pt_row.addWidget(self.el_font_minus_btn); pt_row.addWidget(self.el_sz_lbl); pt_row.addWidget(self.el_font_plus_btn); pt_row.addSpacing(5); pt_row.addWidget(_hdash("#38bdf8", 131)); pt_row.addStretch(1)

        pos_row = QHBoxLayout(); pos_row.addSpacing(2)
        pos_qss = "background:#334155;color:#f8fafc;font-size:15px;padding:0px"
        for sym, dx, dy in (("◀", -4, 0), ("▶", 4, 0), ("▲", 0, -4), ("▼", 0, 4)):
            b = QPushButton(sym); b.setFixedSize(34, 32); b.setStyleSheet(pos_qss)
            b.clicked.connect(lambda _=False, x=dx, y=dy: self._nudge_selected_el(x, y))
            pos_row.addWidget(b)
        self.el_pos_lbl = QLabel("140, 120"); self.el_pos_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.el_pos_lbl.setFixedWidth(58)
        self.el_pos_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:transparent")
        pos_row.addSpacing(5); pos_row.addWidget(_hdash("#ef4444", 10)); pos_row.addWidget(self.el_pos_lbl); pos_row.addWidget(_hdash("#ef4444", 52)); pos_row.addStretch(1)

        btn_col.addLayout(pt_row); btn_col.addLayout(pos_row)
        r_lbl_col = QVBoxLayout(); r_lbl_col.setSpacing(8)
        self._ensure_extra_elements()
        extra_labels = [self.cur_theme["elements"][k]["label"] for k in EXTRA_TELEM_KEYS if k in self.cur_theme["elements"]]
        self.el_extra_top_cb = QComboBox(); self.el_extra_top_cb.setFixedWidth(130); self.el_extra_top_cb.setFixedHeight(32)
        self.el_extra_top_cb.addItems(["None (Off)"] + extra_labels); self.el_extra_top_cb.currentIndexChanged.connect(self._on_extra_combo_changed)
        self.el_extra_bot_cb = QComboBox(); self.el_extra_bot_cb.setFixedWidth(130); self.el_extra_bot_cb.setFixedHeight(32)
        self.el_extra_bot_cb.addItems(["None (Off)"] + extra_labels); self.el_extra_bot_cb.currentIndexChanged.connect(self._on_extra_combo_changed)
        r_lbl_col.addWidget(self.el_extra_top_cb); r_lbl_col.addWidget(self.el_extra_bot_cb)
        vis_col = QVBoxLayout(); vis_col.setContentsMargins(0, 14, 0, 14); vis_col.setSpacing(10)
        vis_col.addWidget(_hdash("#38bdf8", 114), 0, Qt.AlignmentFlag.AlignLeft)
        vis_col.addWidget(self.el_vis_chk, 0, Qt.AlignmentFlag.AlignLeft)
        vis_col.addWidget(_hdash("#ef4444", 102), 0, Qt.AlignmentFlag.AlignLeft)
        el_adj.addLayout(lbl_col); el_adj.addSpacing(6); el_adj.addLayout(vis_col); el_adj.addSpacing(4); el_adj.addLayout(btn_col); el_adj.addStretch(1); el_adj.addLayout(r_lbl_col)
        ctrl.addLayout(el_adj)

        sv_r = QHBoxLayout()
        self.saved_cb = QComboBox(); self._reload_saved_themes_list()
        load_b = QPushButton("Load"); load_b.setStyleSheet(sub_btn_qss); load_b.clicked.connect(self._load_selected_saved_theme)
        save_b = QPushButton("Save Theme As..."); save_b.setStyleSheet("QPushButton{background:#0284c7;color:#fff;border:1px solid #38bdf8;border-radius:6px;padding:6px 10px;font-weight:bold}QPushButton:hover{background:#0369a1}"); save_b.clicked.connect(self._save_theme_as)
        del_b = QPushButton("Delete"); del_b.setStyleSheet("QPushButton{background:#dc2626;color:#fff;border:1px solid #f87171;border-radius:6px;padding:6px 10px;font-weight:bold}QPushButton:hover{background:#b91c1c}"); del_b.clicked.connect(self._delete_selected_saved_theme)
        sv_r.addStretch(1); self.saved_cb.setFixedWidth(185); sv_r.addWidget(self.saved_cb); sv_r.addWidget(load_b); sv_r.addWidget(save_b); sv_r.addWidget(del_b); ctrl.addLayout(sv_r)

        ap_r = QHBoxLayout()
        ah2 = QPushButton("Apply 480×480 AIO"); ah2.setStyleSheet("background:#16a34a;color:#fff;font-weight:bold;padding:8px"); ah2.clicked.connect(self._apply_to_h2)
        atl = QPushButton("Apply 400×400 TL"); atl.setStyleSheet("background:#7c3aed;color:#fff;font-weight:bold;padding:8px"); atl.clicked.connect(self._apply_to_tl)
        ap_r.addWidget(ah2, 1); ap_r.addWidget(atl, 1); ctrl.addLayout(ap_r)

        ctrl.addSpacing(16)
        self.canvas_bot = ThemeCanvasWidget()
        self.canvas_bot.preview_brightness = self.canvas.preview_brightness
        self.canvas_bot.set_theme(self.cur_theme)
        self.canvas_bot.elementSelected.connect(self._sync_el_controls)
        self.canvas_bot.elementMoved.connect(lambda *_: (self.canvas.update(), self._persist_draft()))
        ctrl.addWidget(self.canvas_bot, 0, Qt.AlignmentFlag.AlignCenter)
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
        defaults = {"bg_color1": (15, 23, 42), "bg_color2": (30, 41, 59), "ring_left_color": (0, 180, 255), "ring_right_color": (168, 85, 247), "tick_color": (125, 211, 252), "needle_color": (56, 189, 248), "needle_center_color": (56, 189, 248), "peg_color": (56, 189, 248)}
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
        self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None)
        self._persist_draft()

    def _on_screen_changed(self, idx: int):
        new_sz, old_sz = (480 if idx == 0 else 400), int(self.cur_theme.get("size", 480))
        if new_sz != old_sz:
            self.cur_theme = self._scaled_copy(new_sz)
            self.canvas.preview_brightness = int(self.ts_br_sl.value()) if hasattr(self, "ts_br_sl") else int(self.cur_theme.get("_preview_brightness", 85)); self.canvas.set_theme(self.cur_theme); (self.canvas_bot.set_theme(self.cur_theme) if hasattr(self, "canvas_bot") else None); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()

    def _on_template_selected(self, name: str):
        if name in BUILTIN_TEMPLATES:
            sz_now = 480 if self.screen_cb.currentIndex() == 0 else 400
            self.cur_theme = BUILTIN_TEMPLATES[name](sz_now)
            self.shape_cb.blockSignals(True)
            self.shape_cb.setCurrentIndex(1 if self.cur_theme.get("canvas_shape", "square") == "square" else 0)
            self.shape_cb.blockSignals(False)
        if hasattr(self, "ts_br_sl"):
            br_v = int(self.suite.state.get("h2_lcd_brightness", 85)) if int(self.cur_theme.get("size", 480)) >= 480 else int(self.suite.state.get("tl_lcd_brightness", 85))
            self.cur_theme["_preview_brightness"] = br_v
            self.ts_br_sl.blockSignals(True); self.ts_br_sl.setValue(br_v); self.ts_br_sl.blockSignals(False)
            self.ts_br_lbl.setText(f"{br_v}%")
            self.tk_lbl.setText(f"H:{int(self.cur_theme.get('tick_len', 12))}"); self.tk_w_lbl.setText(f"W:{int(self.cur_theme.get('tick_width', 3))}")
            if hasattr(self, "clk_mode_cb"):
                _cm_now = self.cur_theme.get("clock_mode", "12h_both")
                self.clk_mode_cb.blockSignals(True)
                self.clk_mode_cb.setCurrentIndex(next((i for i, x in enumerate(self._clk_modes) if x[1] == _cm_now), 0))
                self.clk_mode_cb.blockSignals(False)
            if hasattr(self, "hand_style_cb"):
                _hs_now = str(self.cur_theme.get("hand_style", ""))
                self.hand_style_cb.blockSignals(True)
                self.hand_style_cb.setCurrentIndex(next((i for i, x in enumerate(WATCH_HAND_STYLES) if x[1] == _hs_now), 0))
                self.hand_style_cb.blockSignals(False)
            self.canvas.preview_brightness = int(self.ts_br_sl.value()) if hasattr(self, "ts_br_sl") else int(self.cur_theme.get("_preview_brightness", 85)); self.canvas.set_theme(self.cur_theme); (self.canvas_bot.set_theme(self.cur_theme) if hasattr(self, "canvas_bot") else None); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()

    def _on_bg_mode_changed(self, idx: int):
        self.cur_theme["bg_mode"] = ("solid", "gradient", "image")[idx]; self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_theme_color(self, field: str):
        ic = QColor(*self.cur_theme.get(field, [15, 23, 42])); QColorDialog.setCustomColor(0, ic); col = QColorDialog.getColor(ic, self, f"Pick {field}", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid():
            self.cur_theme[field] = [col.red(), col.green(), col.blue()]; self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_watch_dial_selected(self, idx: int):
        if 0 <= idx < len(self._watch_dials):
            _, path = self._watch_dials[idx]
            if not path:
                self.cur_theme["bg_image"] = ""; self.cur_theme["bg_mode"] = "solid"; self.bg_mode_cb.setCurrentIndex(0)
            else:
                self.cur_theme["bg_image"] = path; self.cur_theme["bg_mode"] = "image"; self.bg_mode_cb.setCurrentIndex(2)
                self.cur_theme["ring_style"] = "analog_clock_hands_only"; self.cur_theme["show_dividers"] = False
                for el in self.cur_theme.get("elements", {}).values(): el["visible"] = False
            self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_bg_image(self):
        _dials_dir = pathlib.Path(__file__).resolve().parent / "watch_dials"
        fn, _ = QFileDialog.getOpenFileName(self, "Select Wallpaper Image", str(_dials_dir if _dials_dir.is_dir() else pathlib.Path.home()), "Images (*.png *.jpg *.jpeg *.webp *.svg)")
        if fn and fn.lower().endswith(".svg"):
            from PyQt6.QtSvg import QSvgRenderer
            from PyQt6.QtGui import QImage, QPainter
            out_png = THEMES_DIR / (pathlib.Path(fn).stem + "_svg.png")
            ren = QSvgRenderer(fn)
            qi = QImage(480, 480, QImage.Format.Format_ARGB32); qi.fill(0)
            qp = QPainter(qi); ren.render(qp); qp.end(); qi.save(str(out_png), "PNG")
            fn = str(out_png)
        if fn:
            self.cur_theme["bg_image"] = fn; self.cur_theme["bg_mode"] = "image"; self.bg_mode_cb.setCurrentIndex(2); self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_ring_changed(self, idx: int):
        self.cur_theme["ring_style"] = ("dual_arcs", "full_ring", "minimal_ticks", "none", "tach_needle", "speedo_needle", "analog_clock_dark", "analog_clock_chrono", "analog_clock_skeleton")[idx]; self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _step_tick_dim(self, key: str, delta: int, lo: int, hi: int):
        default_v = 12 if key == "tick_len" else 3
        nxt = max(lo, min(hi, int(self.cur_theme.get(key, default_v)) + delta))
        self.cur_theme[key] = nxt
        self.tk_lbl.setText(f"H:{int(self.cur_theme.get('tick_len', 12))}")
        self.tk_w_lbl.setText(f"W:{int(self.cur_theme.get('tick_width', 3))}")
        self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _refresh_needle_step_labels(self):
        tgt = getattr(self, "_needle_edit_target", "hand")
        is_c, is_p = (tgt == "center"), (tgt == "peg")
        self.nd_l_lbl.setText(f"PR:{int(self.cur_theme.get('peg_ring_w', 3))}" if is_p else f"{'CL' if is_c else 'L'}:{int(self.cur_theme.get('center_len' if is_c else 'needle_len', 85))}%")
        self.nd_w_lbl.setText(f"PW:{int(self.cur_theme.get('peg_size', 12))}" if is_p else f"{'CW' if is_c else 'W'}:{int(self.cur_theme.get('center_width' if is_c else 'needle_width', 2 if is_c else 5))}")
        self.nd_n_lbl.setText(f"#{int(self.cur_theme.get('dial_num_size', 20))}")

    def _step_needle_dim(self, key: str, delta: int, lo: int, hi: int):
        tgt = getattr(self, "_needle_edit_target", "hand")
        if tgt == "center" and key == "needle_len": key, lo, hi = "center_len", 20, 105
        elif tgt == "center" and key == "needle_width": key, lo, hi = "center_width", 1, 10
        elif tgt == "peg" and key == "needle_len": key, lo, hi = "peg_ring_w", 1, 12
        elif tgt == "peg" and key == "needle_width": key, lo, hi = "peg_size", 4, 42
        defs = {"needle_len": 85, "needle_width": 5, "dial_num_size": 20, "center_len": 85, "center_width": 2, "peg_size": 12, "peg_ring_w": 3}
        self.cur_theme[key] = max(lo, min(hi, int(self.cur_theme.get(key, defs[key])) + delta))
        self._refresh_needle_step_labels(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _step_peg_size(self, delta: int):
        nxt = max(4, min(42, int(self.cur_theme.get("peg_size", 12)) + delta))
        self.cur_theme["peg_size"] = nxt
        self.pg_lbl.setText(f"P:{nxt}")
        self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_needle_peg_color(self):
        self._needle_edit_target = "peg"; self._refresh_needle_step_labels()
        cur = self.cur_theme.get("peg_color") or self.cur_theme.get("needle_color", [56, 189, 248])
        ic = QColor(*cur); QColorDialog.setCustomColor(0, ic)
        col = QColorDialog.getColor(ic, self, "Pick Center Pivot Peg Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid(): self.cur_theme["peg_color"] = [col.red(), col.green(), col.blue()]; self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_needle_color(self):
        self._needle_edit_target = "hand"; self._refresh_needle_step_labels()
        cur = self.cur_theme.get("needle_color") or self.cur_theme.get("tick_color", [56, 189, 248])
        ic = QColor(*cur); QColorDialog.setCustomColor(0, ic)
        col = QColorDialog.getColor(ic, self, "Pick Needle / Clock Hand Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid(): self.cur_theme["needle_color"] = [col.red(), col.green(), col.blue()]; self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_needle_center_color(self):
        self._needle_edit_target = "center"; self._refresh_needle_step_labels()
        cur = self.cur_theme.get("needle_center_color", [56, 189, 248])
        ic = QColor(*cur); QColorDialog.setCustomColor(0, ic)
        col = QColorDialog.getColor(ic, self, "Pick Needle Center Inlay Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid(): self.cur_theme["needle_center_color"] = [col.red(), col.green(), col.blue()]; self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_tick_color(self):
        cur = self.cur_theme.get("tick_color") or self.cur_theme.get("ring_left_color", [125, 211, 252])
        ic = QColor(*cur); QColorDialog.setCustomColor(0, ic)
        col = QColorDialog.getColor(ic, self, "Pick Minimal Ticks Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if col.isValid():
            self.cur_theme["tick_color"] = [col.red(), col.green(), col.blue()]
            self._sync_theme_color_btns(); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_clock_mode_changed(self, idx: int):
        if 0 <= idx < len(self._clk_modes):
            self.cur_theme["clock_mode"] = self._clk_modes[idx][1]
            self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_hand_style_changed(self, idx: int):
        if 0 <= idx < len(WATCH_HAND_STYLES):
            self.cur_theme["hand_style"] = WATCH_HAND_STYLES[idx][1]
            if self.cur_theme["hand_style"] and self.cur_theme.get("ring_style") in ("dual_arcs", "full_ring", "minimal_ticks", "none"):
                self.cur_theme["ring_style"] = "analog_clock_hands_only"
                if hasattr(self, "ring_cb"):
                    self.ring_cb.blockSignals(True); self.ring_cb.setCurrentIndex(3); self.ring_cb.blockSignals(False)
            self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_div_toggled(self, chk: bool):
        self.cur_theme["show_dividers"] = bool(chk); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _ensure_extra_elements(self):
        base = default_theme(int(self.cur_theme.get("size", 480)))["elements"]
        els = self.cur_theme.setdefault("elements", {})
        for k, v in base.items():
            if k not in els: els[k] = copy.deepcopy(v)
    def _on_el_combo_changed(self, idx: int):
        if 0 <= idx < len(self._el_keys):
            self._ensure_extra_elements()
            k = self._el_keys[idx]
            if k in ("cpu_load", "gpu_load", "gpu_edge", "gpu_junc", "ssd1_temp", "ssd2_temp", "ssd3_temp", "ssd4_temp", "uptime"):
                self.cur_theme["elements"][k]["visible"] = True
            self.canvas.selected_key = k
        if hasattr(self, "canvas_bot"): self.canvas_bot.selected_key = self.canvas.selected_key; self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._sync_el_controls(k); self._persist_draft()
    def _on_extra_combo_changed(self, idx: int):
        self._ensure_extra_elements()
        avail = [k for k in EXTRA_TELEM_KEYS if k in default_theme(480)["elements"]]
        top_i = self.el_extra_top_cb.currentIndex() if hasattr(self, "el_extra_top_cb") else 0
        bot_i = self.el_extra_bot_cb.currentIndex() if hasattr(self, "el_extra_bot_cb") else 0
        keep = {avail[i - 1] for i in (top_i, bot_i) if 1 <= i <= len(avail)}
        for ek in avail:
            if ek in self.cur_theme["elements"]:
                self.cur_theme["elements"][ek]["visible"] = (ek in keep)
        if 1 <= idx <= len(avail):
            k = avail[idx - 1]; self.canvas.selected_key = k
        else:
            self.canvas.selected_key = self._el_keys[0] if self._el_keys else "cpu_temp"
        if hasattr(self, "canvas_bot"):
            self.canvas_bot.selected_key = self.canvas.selected_key
        self._sync_el_controls(self.canvas.selected_key)
        self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _sync_el_controls(self, key: str):
        if key not in self.cur_theme.get("elements", {}): return
        if key in self._el_keys:
            idx = self._el_keys.index(key)
            for cb in (self.el_cb, getattr(self, "el_font_cb", None), getattr(self, "el_pos_cb", None)):
                if cb is not None:
                    cb.blockSignals(True); cb.setCurrentIndex(idx); cb.blockSignals(False)
        avail = [k for k in EXTRA_TELEM_KEYS if k in default_theme(480)["elements"]]
        if key in avail:
            eidx = avail.index(key) + 1
            for cb in (getattr(self, "el_extra_top_cb", None), getattr(self, "el_extra_bot_cb", None)):
                if cb is not None and cb.currentIndex() == 0: cb.blockSignals(True); cb.setCurrentIndex(eidx); cb.blockSignals(False)
        _top_act = getattr(self, "el_extra_top_cb", None) is not None and self.el_extra_top_cb.currentIndex() > 0
        _bot_act = getattr(self, "el_extra_bot_cb", None) is not None and self.el_extra_bot_cb.currentIndex() > 0
        if getattr(self, "el_font_cb", None) is not None: self.el_font_cb.setEnabled(not _top_act)
        if getattr(self, "el_pos_cb", None) is not None: self.el_pos_cb.setEnabled(not _bot_act)
        el = self.cur_theme["elements"][key]
        self.el_vis_chk.blockSignals(True); self.el_vis_chk.setChecked(bool(el.get("visible", True))); self.el_vis_chk.blockSignals(False)
        self.el_text_ed.blockSignals(True); self.el_text_ed.setText(str(el.get("text", ""))); self.el_text_ed.blockSignals(False)
        if hasattr(self, "el_col_btn"): self._tint_btn(self.el_col_btn, el.get("color", [248, 250, 252]))
        self.el_sz_lbl.setText(f"{int(el.get('size', 22))} pt")
        if hasattr(self, "el_pos_lbl"):
            self.el_pos_lbl.setText(f"{int(el.get('x', 0))}, {int(el.get('y', 0))}")

    def _on_studio_brightness(self, val: int):
        v = max(0, min(100, int(val)))
        self.ts_br_lbl.setText(f"{v}%")
        self.cur_theme["_preview_brightness"] = v
        self.canvas.preview_brightness = v
        if hasattr(self, "canvas_bot"): self.canvas_bot.preview_brightness = v
        self.canvas.repaint(); (self.canvas_bot.repaint() if hasattr(self, "canvas_bot") else None)
        if int(self.cur_theme.get("size", 480)) >= 480:
            if hasattr(self.suite, "h2_br_sl"):
                self.suite.h2_br_sl.setValue(v)
            elif hasattr(self.suite, "on_h2_brightness"):
                self.suite.on_h2_brightness(v)
        else:
            if hasattr(self.suite, "tl_br_sl"):
                self.suite.tl_br_sl.setValue(v)
            elif hasattr(self.suite, "on_tl_brightness"):
                self.suite.on_tl_brightness(v)

    def _on_el_vis_toggled(self, chk: bool):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]: self.cur_theme["elements"][k]["visible"] = bool(chk); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _on_el_text_edited(self, txt: str):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]: self.cur_theme["elements"][k]["text"] = txt; self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _pick_el_color(self):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            ic = QColor(*self.cur_theme["elements"][k].get("color", [248, 250, 252])); QColorDialog.setCustomColor(0, ic); col = QColorDialog.getColor(ic, self, "Pick Text Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
            if col.isValid(): self.cur_theme["elements"][k]["color"] = [col.red(), col.green(), col.blue()]; self._tint_btn(self.el_col_btn, self.cur_theme["elements"][k]["color"]); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _nudge_selected_el(self, dx: int, dy: int):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            sz = int(self.cur_theme.get("size", 480))
            el = self.cur_theme["elements"][k]
            el["x"] = max(12, min(sz - 12, int(el.get("x", 0)) + dx))
            el["y"] = max(12, min(sz - 12, int(el.get("y", 0)) + dy))
            self._sync_el_controls(k); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

    def _step_selected_el_size(self, delta: int):
        k = self.canvas.selected_key
        if k in self.cur_theme["elements"]:
            el = self.cur_theme["elements"][k]
            el["size"] = max(10, min(88, int(el.get("size", 22)) + delta))
            self._sync_el_controls(k); self.canvas.update(); (self.canvas_bot.update() if hasattr(self, "canvas_bot") else None); self._persist_draft()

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
            self.canvas.preview_brightness = int(self.ts_br_sl.value()) if hasattr(self, "ts_br_sl") else int(self.cur_theme.get("_preview_brightness", 85)); self.canvas.set_theme(self.cur_theme); (self.canvas_bot.set_theme(self.cur_theme) if hasattr(self, "canvas_bot") else None); self._sync_theme_color_btns(); self._sync_el_controls(self.canvas.selected_key); self._persist_draft()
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
        _tl_c = self.suite._fan_lcd_cfg(idx); _tl_c["mode"] = "custom_theme"; self.suite._save_fan_lcd_cfg(idx, _tl_c)
        import threading; threading.Thread(target=lambda: self.suite.push_lcd_frame(idx), daemon=True).start(); self.suite.show_status(f"Applied Custom Theme live to TL Fan {idx + 1} (400×400 LCD) ✓")
