#!/usr/bin/env python3
import math, datetime
from PIL import ImageDraw, ImageFont
GAUGE_STYLE_KEYS = ("tach_needle", "speedo_needle", "analog_clock_dark", "analog_clock_chrono", "analog_clock_skeleton", "analog_clock_hands_only")
def _load_fnt(sz: int):
    try:
        return ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", max(9, int(sz)))
    except Exception:
        return ImageFont.load_default()
def _draw_tapered_hand(draw: ImageDraw.ImageDraw, cx: int, cy: int, ang_rad: float, length: float, tail: float, width: int, color: tuple, center_color: tuple = None, center_len_ratio: float = 0.85, center_w: int = 2, peg_size: int = 12, peg_ring_w: int = 3, peg_color: tuple = None):
    ca, sa = math.cos(ang_rad), math.sin(ang_rad)
    pa, psa = math.cos(ang_rad + math.pi / 2), math.sin(ang_rad + math.pi / 2)
    tip = (cx + length * ca, cy + length * sa); back = (cx - tail * ca, cy - tail * sa); hw = max(1.5, width * 0.65)
    draw.polygon([tip, (cx + hw * pa, cy + hw * psa), back, (cx - hw * pa, cy - hw * psa)], fill=color)
    if center_color and int(center_w) > 0:
        c_tip = (cx + (length * center_len_ratio) * ca, cy + (length * center_len_ratio) * sa)
        c_back = (cx - (tail * 0.55) * ca, cy - (tail * 0.55) * sa)
        chw = max(1.6, int(center_w) * 1.15)
        draw.polygon([c_tip, (cx + chw * pa, cy + chw * psa), c_back, (cx - chw * pa, cy - chw * psa)], fill=tuple(center_color))
def draw_special_gauge(draw: ImageDraw.ImageDraw, sz: int, style: str, pct: float = 0.45, tick_len: int = 16, tick_width: int = 4, needle_color: tuple = (56, 189, 248), ring_color: tuple = (148, 163, 184), label_text: str = "", analog_tz: str = "12h", num_pt: int = 0, needle_len_pct: int = 0, needle_w: int = 0, tick_color: tuple = None, center_color: tuple = None, center_len_pct: int = 85, center_w: int = 2, peg_size: int = 12, peg_ring_w: int = 3, peg_color: tuple = None):
    cx = cy = sz // 2; s = sz / 480.0; rad = sz // 2 - int(round(14 * s))
    len_scale = max(0.35, min(1.20, int(needle_len_pct) / 100.0)) if int(needle_len_pct) > 0 else max(0.45, min(1.15, 0.55 + (max(4, min(48, int(tick_len))) / 48.0) * 0.60))
    w_px = max(1, min(18, int(needle_w))) if int(needle_w) > 0 else max(2, min(16, int(tick_width)))
    tk_c = tuple(tick_color) if tick_color else ring_color
    pct = max(0.0, min(1.0, float(pct)))
    if style in ("tach_needle", "speedo_needle"):
        is_tach = (style == "tach_needle"); start_deg = 150.0 if is_tach else 135.0; sweep_deg = 240.0 if is_tach else 270.0; steps = 40 if is_tach else 54
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(36, 48, 68), width=max(2, int(4 * s)))
        ib = rad - int(6 * s); draw.ellipse((cx - ib, cy - ib, cx + ib, cy + ib), outline=(22, 30, 46), width=max(1, int(2 * s)))
        for i in range(steps + 1):
            frac = i / steps; a = math.radians(start_deg + frac * sweep_deg); is_maj = (i % (5 if is_tach else 6) == 0)
            t_maj = max(10, int(tick_len)); t_min = max(5, t_maj // 2)
            t_in = rad - int((t_maj if is_maj else t_min) * s); t_out = rad - int(4 * s); in_red = (is_tach and frac >= 0.78) or (not is_tach and frac >= 0.85)
            w_maj = max(2, int(tick_width)); w_min = max(1, w_maj // 2)
            draw.line((cx + int(t_in * math.cos(a)), cy + int(t_in * math.sin(a)), cx + int(t_out * math.cos(a)), cy + int(t_out * math.sin(a))), fill=(239, 68, 68) if in_red else (tk_c if is_maj else (71, 85, 105)), width=max(1, int((w_maj if is_maj else w_min) * s)))
            if is_maj:
                f_sz = int(num_pt * s) if num_pt > 0 else int((16 if is_tach else 14) * s)
                nr = rad - int((t_maj + 18) * s); draw.text((cx + int(nr * math.cos(a)), cy + int(nr * math.sin(a))), str(i // 5) if is_tach else str(int(round(frac * 100))), fill=(248, 113, 113) if in_red else (203, 213, 225), font=_load_fnt(f_sz), anchor="mm")
        if label_text: draw.text((cx, cy + int(76 * s)), label_text, fill=(148, 163, 184), font=_load_fnt(int(15 * s)), anchor="mm")
        _draw_tapered_hand(draw, cx, cy, math.radians(start_deg + pct * sweep_deg), (rad - int(28 * s)) * len_scale, int(24 * s), max(2, int(w_px * 1.35 * s)), needle_color, center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(int(center_w) * s)))
        pc = tuple(peg_color) if peg_color else needle_color; cr = max(4, int(int(peg_size) * s)); prw = max(1, int(int(peg_ring_w) * s))
        draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(20, 28, 44), outline=pc, width=prw)
        dr = max(2, int(cr * 0.42)); draw.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=pc); return
    if style == "analog_clock_hands_only":
        now = datetime.datetime.now(datetime.timezone.utc) if analog_tz == "utc" else datetime.datetime.now(); sec = now.second + now.microsecond / 1_000_000.0; minute = now.minute + sec / 60.0; hour = (now.hour + minute / 60.0) if analog_tz == "24h" else ((now.hour % 12) + minute / 60.0); hr_step = 15.0 if analog_tz == "24h" else 30.0
        _draw_tapered_hand(draw, cx, cy, math.radians(-90 + hour * hr_step), (rad - int(78 * s)) * len_scale, int(16 * s), max(3, int((w_px + 2) * s)), (248, 250, 252), center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(int(center_w) * s)))
        _draw_tapered_hand(draw, cx, cy, math.radians(-90 + minute * 6.0), (rad - int(36 * s)) * len_scale, int(20 * s), max(2, int(w_px * s)), (226, 232, 240), center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(int(center_w) * s)))
        _draw_tapered_hand(draw, cx, cy, math.radians(-90 + sec * 6.0), (rad - int(22 * s)) * len_scale, int(26 * s), max(1, int(max(1, w_px - 2) * s)), needle_color, center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(max(1, int(center_w) - 1) * s)))
        pc = tuple(peg_color) if peg_color else needle_color; cr = max(4, int(int(peg_size) * s)); prw = max(1, int(int(peg_ring_w) * s)); draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(15, 23, 42), outline=pc, width=prw); dr = max(2, int(cr * 0.42)); draw.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=pc); return
    if style == "analog_clock_dark":
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(11, 15, 25), outline=(71, 85, 105), width=max(2, int(4 * s)))
        ri = rad - int(8 * s); draw.ellipse((cx - ri, cy - ri, cx + ri, cy + ri), outline=(30, 41, 59), width=max(1, int(2 * s)))
    elif style == "analog_clock_chrono":
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(14, 20, 32), outline=ring_color, width=max(2, int(4 * s)))
        sr = int(46 * s)
        for sx, sy in ((cx - int(72 * s), cy + int(18 * s)), (cx + int(72 * s), cy + int(18 * s)), (cx, cy + int(78 * s))):
            draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(10, 14, 22), outline=(51, 65, 85), width=max(1, int(2 * s)))
    else:
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(12, 14, 20), outline=(180, 145, 75), width=max(2, int(4 * s)))
        for gr, gx, gy, gc in ((int(78 * s), cx - int(26 * s), cy - int(18 * s), (120, 96, 48)), (int(56 * s), cx + int(34 * s), cy + int(24 * s), (94, 110, 130))):
            draw.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), outline=gc, width=max(2, int(3 * s)))
            for gd in range(0, 360, 30): draw.line((gx, gy, gx + int(gr * math.cos(math.radians(gd))), gy + int(gr * math.sin(math.radians(gd)))), fill=gc, width=max(1, int(2 * s)))
    for m in range(60):
        a = math.radians(-90 + m * 6); is_hr = (m % 5 == 0); t_hr = max(10, int(tick_len)); t_mn = max(5, t_hr // 2)
        t1 = rad - int((t_hr if is_hr else t_mn) * s); t2 = rad - int(4 * s)
        w_hr = max(2, int(tick_width)); w_mn = max(1, w_hr // 2)
        draw.line((cx + int(t1 * math.cos(a)), cy + int(t1 * math.sin(a)), cx + int(t2 * math.cos(a)), cy + int(t2 * math.sin(a))), fill=tk_c if is_hr else (71, 85, 105), width=max(1, int((w_hr if is_hr else w_mn) * s)))
        if is_hr:
            hr_n = 12 if m == 0 else m // 5
            if style != "analog_clock_chrono" or hr_n in (12, 3, 6, 9):
                f_sz = int(num_pt * s) if num_pt > 0 else int(20 * s)
                nr = rad - int((t_hr + 20) * s); draw.text((cx + int(nr * math.cos(a)), cy + int(nr * math.sin(a))), str(hr_n), fill=(226, 232, 240), font=_load_fnt(f_sz), anchor="mm")
    now = datetime.datetime.now(datetime.timezone.utc) if analog_tz == "utc" else datetime.datetime.now(); sec = now.second + now.microsecond / 1_000_000.0; minute = now.minute + sec / 60.0; hour = (now.hour + minute / 60.0) if analog_tz == "24h" else ((now.hour % 12) + minute / 60.0); hr_step = 15.0 if analog_tz == "24h" else 30.0
    _draw_tapered_hand(draw, cx, cy, math.radians(-90 + hour * hr_step), (rad - int(78 * s)) * len_scale, int(16 * s), max(3, int((w_px + 2) * s)), (248, 250, 252), center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(int(center_w) * s)))
    _draw_tapered_hand(draw, cx, cy, math.radians(-90 + minute * 6.0), (rad - int(36 * s)) * len_scale, int(20 * s), max(2, int(w_px * s)), (226, 232, 240), center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(int(center_w) * s)))
    _draw_tapered_hand(draw, cx, cy, math.radians(-90 + sec * 6.0), (rad - int(22 * s)) * len_scale, int(26 * s), max(1, int(max(1, w_px - 2) * s)), needle_color, center_color=center_color, center_len_ratio=max(0.2, min(1.05, int(center_len_pct) / 100.0)), center_w=max(1, int(max(1, int(center_w) - 1) * s)))
    pc = tuple(peg_color) if peg_color else needle_color; cr = max(4, int(int(peg_size) * s)); prw = max(1, int(int(peg_ring_w) * s))
    draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(15, 23, 42), outline=pc, width=prw)
    dr = max(2, int(cr * 0.42)); draw.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=pc)
