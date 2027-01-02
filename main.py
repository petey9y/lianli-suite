import io
from PIL import Image, ImageEnhance
from theme_designer import ThemeDesignerWidget, render_custom_theme_jpg, _get_extra_telemetry
import shutil
from PyQt6.QtGui import QCursor
#!/usr/bin/env python3
import os, sys, json, glob, pathlib, copy, subprocess, threading, time
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QRadioButton,
    QPushButton, QGroupBox, QColorDialog, QButtonGroup, QSlider, QComboBox,
    QCheckBox, QFileDialog, QFrame, QStackedWidget, QInputDialog, QScrollArea,
    QSystemTrayIcon, QMenu
)
from PyQt6.QtGui import QColor, QIcon, QPixmap, QPainter, QPainterPath, QAction
from PyQt6.QtCore import Qt, QTimer, QSize
from engine import WirelessEngine
from lcd_engine import TlLcdEngine, read_gpu_temp
from h2_lcd_engine import HydroShift2LcdEngine
from wayland_mirror import WaylandDesktopMirror
from red_back_renderer import RedBackThemeRenderer
from curve_widget import CurveGraphWidget
from led_strip_engine import build_led_strips_tab

SUITE_DIR = pathlib.Path(__file__).resolve().parent
CONFIG_DIR = pathlib.Path.home() / ".config" / "lianli-suite"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
STATE_PATH = CONFIG_DIR / "profile.json"
if not STATE_PATH.exists() and (SUITE_DIR / "profile.json").exists():
    try:
        shutil.copy2(SUITE_DIR / "profile.json", STATE_PATH)
    except Exception:
        pass
TEMP_POINTS = (30.0, 45.0, 60.0, 75.0, 85.0)

def _tl_ring_br_scale(pct: int) -> float:
    v = max(0.0, min(100.0, float(pct))) / 100.0
    return 0.0 if v <= 0.0 else (v ** 1.343)

DEFAULT_STATE = {
    "mode": "windows_hold",
    "tl_enabled": True,
    "tl_ring_color": list((0, 180, 255)),
    "tl_ring_brightness": 100,
    "aio_ring_enabled": True,
    "aio_ring_color": list((0, 180, 255)),
            "gauge_presets": {
        "Cyan & Purple Dual Ring": {
            "split_rings": True,
            "arc_mode": "CPU / GPU",
            "fonts": {"CPU Label": 22, "CPU Temp": 68, "GPU Label": 22, "GPU Temp": 68, "Pump RPM": 30, "Clock": 24},
            "positions": {
                "CPU Label": list((134, 102)), "CPU Temp": list((134, 162)),
                "GPU Label": list((266, 102)), "GPU Temp": list((266, 162)),
                "Pump RPM": list((200, 252)), "Clock": list((200, 306))
            },
            "colors": {
                "Solid Ring": list((0, 180, 255)), "Left Arc": list((0, 180, 255)), "Right Arc": list((168, 85, 247)),
                "CPU Label": list((148, 163, 184)), "CPU Temp": list((248, 250, 252)),
                "GPU Label": list((148, 163, 184)), "GPU Temp": list((248, 250, 252)),
                "Pump RPM": list((0, 180, 255)), "Clock": list((148, 163, 184))
            }
        },
        "Stealth Ice Solid": {
            "split_rings": False,
            "arc_mode": "Peak (CPU/GPU)",
            "fonts": {"CPU Label": 20, "CPU Temp": 72, "GPU Label": 20, "GPU Temp": 72, "Pump RPM": 28, "Clock": 22},
            "positions": {
                "CPU Label": list((134, 102)), "CPU Temp": list((134, 162)),
                "GPU Label": list((266, 102)), "GPU Temp": list((266, 162)),
                "Pump RPM": list((200, 252)), "Clock": list((200, 306))
            },
            "colors": {
                "Solid Ring": list((56, 189, 248)), "Left Arc": list((56, 189, 248)), "Right Arc": list((14, 165, 233)),
                "CPU Label": list((148, 163, 184)), "CPU Temp": list((224, 242, 254)),
                "GPU Label": list((148, 163, 184)), "GPU Temp": list((224, 242, 254)),
                "Pump RPM": list((56, 189, 248)), "Clock": list((100, 116, 139))
            }
        },
        "Crimson Performance": {
            "split_rings": True,
            "arc_mode": "CPU / GPU",
            "fonts": {"CPU Label": 22, "CPU Temp": 70, "GPU Label": 22, "GPU Temp": 70, "Pump RPM": 30, "Clock": 24},
            "positions": {
                "CPU Label": list((134, 102)), "CPU Temp": list((134, 162)),
                "GPU Label": list((266, 102)), "GPU Temp": list((266, 162)),
                "Pump RPM": list((200, 252)), "Clock": list((200, 306))
            },
            "colors": {
                "Solid Ring": list((239, 68, 68)), "Left Arc": list((239, 68, 68)), "Right Arc": list((245, 158, 11)),
                "CPU Label": list((252, 165, 165)), "CPU Temp": list((254, 242, 242)),
                "GPU Label": list((253, 230, 138)), "GPU Temp": list((255, 251, 235)),
                "Pump RPM": list((248, 113, 113)), "Clock": list((148, 163, 184))
            }
        }
    },
    "h2_lcd_mode": "telemetry",
    "h2_lcd_image": "",
    "h2_lcd_brightness": 85,
    "h2_lcd_rotation": 0,
    "h2_lcd_split_rings": True,
    "h2_lcd_arc_mode": "CPU / GPU",
    "h2_lcd_fonts": {"CPU Label": 26, "CPU Temp": 82, "GPU Label": 26, "GPU Temp": 82, "Pump RPM": 36, "Clock": 28},
    "h2_lcd_positions": {
        "CPU Label": list((160, 122)), "CPU Temp": list((160, 194)),
        "GPU Label": list((320, 122)), "GPU Temp": list((320, 194)),
        "Pump RPM": list((240, 304)), "Clock": list((240, 368))
    },
    "h2_lcd_colors": {
        "Solid Ring": list((0, 180, 255)), "Left Arc": list((0, 180, 255)), "Right Arc": list((168, 85, 247)),
        "CPU Label": list((148, 163, 184)), "CPU Temp": list((248, 250, 252)),
        "GPU Label": list((148, 163, 184)), "GPU Temp": list((248, 250, 252)),
        "Pump RPM": list((0, 180, 255)), "Clock": list((148, 163, 184))
    },
    "tl_lcd_mode": "telemetry",
    "tl_lcd_image": "",
    "tl_lcd_brightness": 80,
    "tl_lcd_rotation": 0,
    "tl_lcd_fonts": {"CPU Label": 22, "CPU Temp": 68, "GPU Label": 22, "GPU Temp": 68, "Pump RPM": 30, "Clock": 24},
    "tl_lcd_accent": list((0, 180, 255)),
    "tl_lcd_split_rings": True,
    "tl_lcd_colors": {
        "Solid Ring": list((0, 180, 255)), "Left Arc": list((0, 180, 255)), "Right Arc": list((168, 85, 247)),
        "CPU Label": list((148, 163, 184)), "CPU Temp": list((248, 250, 252)),
        "GPU Label": list((148, 163, 184)), "GPU Temp": list((248, 250, 252)),
        "Pump RPM": list((0, 180, 255)), "Clock": list((148, 163, 184))
    },
    "tl_lcd_positions": {
        "CPU Label": list((126, 96)), "CPU Temp": list((126, 160)),
        "GPU Label": list((274, 96)), "GPU Temp": list((274, 160)),
        "Pump RPM": list((200, 258)), "Clock": list((200, 316))
    },
    "windows_colors": {
        "Center": list((7, 107, 118)),
        "Inner": list((0, 180, 255)),
        "Outer": list((7, 107, 118)),
    },
    "colors": {
        "Center": list((7, 107, 118)),
        "Inner": list((0, 180, 255)),
        "Outer": list((7, 107, 118)),
    },
    "curves": {
        "Fans": list((28, 38, 52, 72, 100)),
        "Pump": list((15, 20, 35, 65, 100)),
    }
}

def load_state():
    st = copy.deepcopy(DEFAULT_STATE)
    if STATE_PATH.exists():
        try:
            st.update(json.loads(STATE_PATH.read_text()))
        except Exception:
            pass
    return st

def save_state(st):
    STATE_PATH.write_text(json.dumps(st, indent=2))

def read_cpu_temp() -> float:
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        p = pathlib.Path(hw)
        try:
            if (p / "name").read_text().strip() == "k10temp" and (p / "temp1_input").exists():
                return int((p / "temp1_input").read_text().strip()) / 1000.0
        except Exception:
            pass
    return 40.0

def interpolate_curve(temp_c: float, pcts, temp_pts=None) -> int:
    t_axis = tuple(temp_pts) if temp_pts else TEMP_POINTS
    pts = list(zip(t_axis, pcts))
    if temp_c <= pts[0][0]:
        return int(pts[0][1])
    if temp_c >= pts[-1][0]:
        return int(pts[-1][1])
    for i in range(len(pts) - 1):
        t0, p0 = pts[i]
        t1, p1 = pts[i + 1]
        if t0 <= temp_c <= t1:
            ratio = (temp_c - t0) / (t1 - t0)
            return int(round(p0 + ratio * (p1 - p0)))
    return 50

from PyQt6.QtCore import QEvent, QObject

class _NoAccidentalWheelFilter(QObject):
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and isinstance(obj, (QComboBox, QSlider)):
            if not obj.hasFocus():
                ev.ignore()
                return True
        return super().eventFilter(obj, ev)

class StandaloneSuite(QWidget):
    def __init__(self):
        super().__init__()
        self.state = load_state()
        self.engine = WirelessEngine()
        self.tl_lcd = TlLcdEngine(0)
        self.extra_lcds = [TlLcdEngine(i) for i in range(1, 8)]
        self.h2_lcd = HydroShift2LcdEngine()
        self.desk_mirror = WaylandDesktopMirror()
        self.red_back = RedBackThemeRenderer()
        self.red_back.ensure_loaded()
        self._h2_push_lock = threading.Lock()
        self.stop_flag = False
        self.last_cpu = 40.0
        self.last_gpu = 0.0
        self.live_pump_rpm = 0; self.live_coolant_c = 0.0
        self.popups = []

        self.setWindowTitle("Lian Li Suite for Linux")
        self.setObjectName("mainRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumWidth(880)
        self.resize(900, 620)
        self.setStyleSheet(
            "QWidget{background:transparent;color:#e2e8f0;font-family:sans-serif} "
            "QGroupBox{background:#1c202b;border:1px solid #2d3548;border-radius:8px;margin-top:6px;padding-top:26px;padding-bottom:10px;padding-left:12px;padding-right:12px;font-weight:bold;color:#38bdf8} "
            "QGroupBox::title{subcontrol-origin:padding;subcontrol-position:top left;top:8px;left:10px;padding:0 4px} "
            "QRadioButton{spacing:8px;padding:3px;font-size:13px} "
            "QCheckBox{spacing:8px;padding:3px} QCheckBox::indicator{width:16px;height:16px;border-radius:4px;border:2px solid #facc15;background:#0f172a} QCheckBox::indicator:checked{background:#facc15;border:2px solid #fef08a;image:url(/home/lnx/lianli-suite/check.svg)} "
            "QPushButton{border-radius:6px;padding:7px 12px;font-weight:bold} "
            "QComboBox{background:#0f172a;border:1px solid #334155;border-radius:5px;padding:5px 10px;color:#f8fafc;font-weight:bold} "
            "QSlider::groove:horizontal{height:6px;background:#0f172a;border-radius:3px} "
            "QSlider::handle:horizontal{background:#38bdf8;width:14px;height:14px;margin:-4px 0;border-radius:7px} "
            "QSlider::sub-page:horizontal{background:#0284c7;border-radius:3px}"
        )

        root = QVBoxLayout(self)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.nav_frame = QFrame()
        self.nav_frame.setObjectName("navFrame")
        self.nav_frame.setStyleSheet("QFrame#navFrame{background:#181b24;border:1px solid #334155;border-radius:10px}")
        self.nav_frame.setFixedWidth(220)
        nav_lay = QVBoxLayout(self.nav_frame)
        nav_lay.setContentsMargins(10, 12, 10, 12)
        nav_lay.setSpacing(8)

        nav_title = QLabel("MODULES")
        nav_title.setStyleSheet("font-size:11px;font-weight:bold;color:#64748b;letter-spacing:1px;background:transparent")
        nav_lay.addWidget(nav_title)

        self.stack = QStackedWidget()
        self.nav_btns = []
        nav_items = (
            "RGB Fan Lighting",
            "LED Strips",
            "Fan & Pump Curves",
            "TL Rear LCD (400x400)",
            "HydroShift II LCD (480x480)",
            "LCD Theme Studio",
            "System Monitor",
            "Settings",
            "Instruction Manual",
        )
        for idx, label in enumerate(nav_items):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx + 1: self.select_page(i))
            nav_lay.addWidget(btn)
            self.nav_btns.append(btn)

        nav_lay.addStretch()

        home_btn = QPushButton("About / Home")
        home_btn.setStyleSheet("background:#1e293b;color:#38bdf8;font-size:11px;border:1px solid #334155")
        home_btn.clicked.connect(lambda: self.select_page(0))
        nav_lay.addWidget(home_btn)

        pop_btn = QPushButton("Open Current in Window")
        pop_btn.setStyleSheet("background:#1e293b;color:#94a3b8;font-size:11px;border:1px solid #334155")
        pop_btn.clicked.connect(self.pop_out_current)
        nav_lay.addWidget(pop_btn)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(6)
        top_hdr = QHBoxLayout()
        top_hdr.setContentsMargins(4, 0, 4, 0)
        top_hdr.setSpacing(8)
        top_hdr.addStretch(1)
        title_stack = QVBoxLayout()
        title_stack.setSpacing(2)
        hdr = QLabel("Lian Li Suite for Linux")
        hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hdr.setStyleSheet("font-size:17px;font-weight:bold;color:#f8fafc")
        title_stack.addWidget(hdr)
        _hwx_r = QHBoxLayout(); _hwx_r.setSpacing(4); _hwx_r.addStretch(1)
        self.hdr_wx_lbl = QLabel("🌤️ Loading weather..."); self.hdr_wx_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.hdr_wx_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#fde047;background:#0f172a;border:1px solid #334155;border-radius:6px;padding:1px 10px")
        _hwx_b = QPushButton("↻"); _hwx_b.setFixedSize(20, 20); _hwx_b.setToolTip("Refresh Weather"); _hwx_b.setStyleSheet("font-size:11px;font-weight:bold;padding:0px;border:1px solid #334155;border-radius:5px;background:#0f172a;color:#94a3b8"); _hwx_b.clicked.connect(self._refresh_sysmon_weather)
        _hwx_r.addWidget(self.hdr_wx_lbl); _hwx_r.addWidget(_hwx_b); _hwx_r.addStretch(1); title_stack.addLayout(_hwx_r)
        self.live = QLabel("CPU: -- | GPU: -- | Pump: -- | Devs: --")
        self.live.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live.setStyleSheet("color:#38bdf8;font-size:12px;font-weight:bold")
        title_stack.addWidget(self.live)
        top_hdr.addLayout(title_stack)
        top_hdr.addStretch(1)
        self.corner_ico = QLabel()
        self.corner_ico.setFixedSize(64, 68)
        self.corner_ico.setContentsMargins(0, 0, 0, 6)
        self.corner_ico.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.corner_ico.setStyleSheet("background:transparent;border:none")
        _ico_p = SUITE_DIR / "icon.png"
        if _ico_p.exists():
            self.corner_ico.setPixmap(QPixmap(str(_ico_p)).scaled(62, 62, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        top_hdr.addWidget(self.corner_ico)
        top_hdr.addSpacing(28)
        right_col.addLayout(top_hdr)
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setStyleSheet("QScrollArea{background:transparent;border:none} QScrollBar:vertical{background:#0f172a;width:8px;border-radius:4px} QScrollBar::handle:vertical{background:#334155;border-radius:4px}")
        self.page_scroll.setWidget(self.stack)
        right_col.addWidget(self.page_scroll, 1)
        self.setMinimumSize(640, 480)
        self._wheel_guard = _NoAccidentalWheelFilter(self)
        QApplication.instance().installEventFilter(self._wheel_guard)
        for _w_cls in (QComboBox, QSlider):
            for _w_obj in self.findChildren(_w_cls):
                _w_obj.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        _scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        _max_w = (_scr.width() - 40) if _scr else 1920
        _max_h = (_scr.height() - 40) if _scr else 1080
        _ws = self.state.get("window_size")
        if isinstance(_ws, (list, tuple)) and len(_ws) == 2:
            _w = min(_max_w, max(860, int(_ws[0])))
            _h = min(_max_h, max(640, int(_ws[1])))
        else:
            _w = min(_max_w, 880)
            _h = min(_max_h, 680)
        self.resize(_w, _h)
        _wp = self.state.get("window_pos")
        if isinstance(_wp, (list, tuple)) and len(_wp) == 2 and _scr:
            _x = max(_scr.left(), min(_scr.right() - _w, int(_wp[0])))
            _y = max(_scr.top(), min(_scr.bottom() - _h, int(_wp[1])))
            self.move(_x, _y)
        elif _scr:
            self.move(_scr.left() + max(0, (_scr.width() - _w) // 2), _scr.top() + max(0, (_scr.height() - _h) // 2))

        body.addWidget(self.nav_frame)
        body.addLayout(right_col, 1)
        root.addLayout(body)

        self.pages = [
            self._build_welcome_page(),
            self._build_lighting_page(),
            build_led_strips_tab(self),
            self._build_curves_page(),
            self._build_tl_lcd_page(),
            self._build_h2_lcd_page(),
            self._build_theme_designer_page(),
            self._build_sysmon_page(),
            self._build_settings_page(),
            self._build_manual_page(),
        ]
        for pg in self.pages:
            self.stack.addWidget(pg)
        for _w_cls in (QComboBox, QSlider):
            for _w_obj in self.findChildren(_w_cls):
                _w_obj.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._apply_ui_appearance()

        self.status = QLabel("")
        self.status.setStyleSheet("color:#4ade80;font-size:12px;margin-top:4px")
        root.addWidget(self.status)
        self._status_tmr = QTimer(self)
        self._status_tmr.setSingleShot(True)
        self._status_tmr.timeout.connect(lambda: self.status.setText(""))
        self.show_status("Starting standalone hardware loop...")

        if int(self.state.get("h2_wireless_theme", 0)) == 1:
            self.red_back.ensure_loaded()
            threading.Thread(target=self.push_h2_frame, daemon=True).start()
        self.select_page(0)
        self.worker = threading.Thread(target=self.hw_loop, daemon=True)
        self.worker.start()
        self.lcd_worker = threading.Thread(target=self.lcd_loop, daemon=True)
        self.lcd_worker.start()
        self.lcd_prev_worker = threading.Thread(target=self.lcd_preview_loop, daemon=True)
        self.lcd_prev_worker.start()
        self._identifying_fan = False
        self.rgb_anim_worker = threading.Thread(target=self._rgb_anim_loop, daemon=True)
        self.rgb_anim_worker.start()
        self._force_quit = False
        self._init_tray()
        self.tmr = QTimer(self)
        self.tmr.timeout.connect(self.refresh_ui)
        self.tmr.start(1000)

    def show_status(self, msg: str, timeout_ms: int = 8000):
        self.status.setText(msg)
        if hasattr(self, "_status_tmr"):
            self._status_tmr.start(timeout_ms)

    def _pos_curve_tools(self):
        if hasattr(self, "curve_top_tools") and hasattr(self, "curve_rb_box"):
            self.curve_top_tools.adjustSize()
            self.curve_top_tools.move(max(10, self.curve_rb_box.width() - self.curve_top_tools.width() - 12), 6)

    def select_page(self, idx: int):
        QTimer.singleShot(0, self._pos_curve_tools)
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.nav_btns):
            b.blockSignals(True)
            active = (i + 1 == idx)
            b.setChecked(active)
            if active:
                b.setStyleSheet("text-align:left;padding:10px 12px;background:#0284c7;color:#ffffff;border-radius:6px")
            else:
                b.setStyleSheet("text-align:left;padding:10px 12px;background:#0f172a;color:#cbd5e1;border:1px solid #1e293b;border-radius:6px")
            b.blockSignals(False)

    def pop_out_current(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            return
        m_idx = idx - 1
        titles = ("RGB Fan Lighting", "Fan & Pump Curves", "TL Rear LCD (400x400)", "HydroShift II LCD (480x480)", "Settings")
        win = QWidget()
        win.setWindowTitle(f"Lian Li — {titles[m_idx]}")
        win.setStyleSheet(self.styleSheet())
        win.setFixedWidth(500)
        wl = QVBoxLayout(win)
        builders = (self._build_lighting_page, self._build_curves_page, self._build_tl_lcd_page, self._build_h2_lcd_page, self._build_settings_page)
        wl.addWidget(builders[m_idx]())
        win.show()
        self.popups.append(win)

    def _build_welcome_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.addStretch()
        card = QFrame()
        card.setStyleSheet("QFrame{background:#1c202b;border:1px solid #334155;border-radius:12px;padding:24px}")
        cl = QVBoxLayout(card)
        cl.setSpacing(10)
        title = QLabel("Lian Li Suite for Linux")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:21px;font-weight:bold;color:#38bdf8;border:none;background:transparent")
        sub = QLabel("100% Standalone USB/RF Fan, RGB & LCD Controller")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("font-size:13px;color:#cbd5e1;border:none;background:transparent")
        prep = QLabel("Prepared by: Gary Costigan")
        prep.setAlignment(Qt.AlignmentFlag.AlignCenter)
        prep.setStyleSheet("font-size:15px;font-weight:bold;color:#ffef00;margin-top:8px;border:none;background:transparent")
        hint = QLabel("Click any module in the left pane to open its controls here.")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("font-size:12px;color:#94a3b8;margin-top:12px;border:none;background:transparent")
        lic_home = QLabel("Copyright © 2026 Gary Costigan • GPL-3.0 License")
        lic_home.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lic_home.setStyleSheet("font-size:12px;font-weight:bold;color:#cbd5e1;margin-top:2px;border:none;background:transparent")
        cl.addWidget(title)
        cl.addWidget(sub)
        cl.addWidget(prep)
        wip_home = QLabel("⚠️  Work in Progress (Beta): Under active development — some features or hardware combinations may not work on every system yet.")
        wip_home.setWordWrap(True)
        wip_home.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wip_home.setStyleSheet("background:#1e1b18;border:1px solid #d97706;border-radius:6px;color:#fbbf24;font-size:12px;padding:8px 12px;margin-top:8px")
        cl.addWidget(lic_home)
        cl.addWidget(hint)
        cl.addWidget(wip_home)
        lay.addWidget(card)
        lay.addStretch()
        return pg

    def _build_lighting_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(0, 0, 0, 0)

        fx_box = QGroupBox("Lighting Effect Mode (Static & Animated RF)")
        self.sync_racks_chk = QCheckBox("Sync All Racks", fx_box)
        self.sync_racks_chk.setChecked(bool(self.state.get("rgb_sync_racks", False)))
        self.sync_racks_chk.setStyleSheet("color:#eab308;font-weight:bold;font-size:12px;background:transparent")
        def _on_sync_racks(checked: bool):
            self.state["rgb_sync_racks"] = bool(checked)
            save_state(self.state)
            if self.state.get("rgb_effect_mode", "static") != "static":
                threading.Thread(target=self.push_hw_effect_now, daemon=True).start()
        self.sync_racks_chk.toggled.connect(_on_sync_racks)
        self.sync_racks_chk.adjustSize()
        self.fx_box_ref = fx_box
        _orig_fx_resize = fx_box.resizeEvent
        def _fx_resize(ev):
            self.sync_racks_chk.adjustSize()
            self.sync_racks_chk.move(365, 11)
            if _orig_fx_resize:
                _orig_fx_resize(ev)
        fx_box.resizeEvent = _fx_resize
        QTimer.singleShot(0, lambda: self.sync_racks_chk.move(365, 11))
        fxl = QVBoxLayout(fx_box)
        fxl.setSpacing(8)
        fx_row = QHBoxLayout()
        fx_lbl = QLabel("Effect Style:")
        fx_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#e2e8f0;background:transparent")
        self.fx_mode_cb = QComboBox()
        self._fx_modes = (
            ("Static (Custom Colors)", "static"),
            ("Cycle All Effects", "cycle_all"),
            ("Rainbow Wave", "rainbow_wave"),
            ("Soft Rainbow", "soft_rainbow"),
            ("Moody Rainbow", "moody_rainbow"),
            ("Rainbow Swirl", "rainbow_swirl"),
            ("Spectrum Cycle", "spectrum_cycle"),
            ("Color Breathing", "breathing"),
            ("Meteor Chase", "meteor_chase"),
            ("Neon Pulse (Cyberpunk)", "neon_pulse"),
            ("Dual-Tone Shift", "dual_tone"),
        )
        for label, _ in self._fx_modes:
            self.fx_mode_cb.addItem(label)
        cur_fx = self.state.get("rgb_effect_mode", "static")
        cur_idx = next((i for i, (_, k) in enumerate(self._fx_modes) if k == cur_fx), 0)
        self.fx_mode_cb.setCurrentIndex(cur_idx)
        self.fx_mode_cb.currentIndexChanged.connect(self.on_fx_mode_changed)
        self.fx_mode_cb.setFixedWidth(250)

        self.fx_cycle_lbl = QLabel("Every:")
        self.fx_cycle_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.fx_cycle_cb = QComboBox()
        self._cycle_opts = (("15 sec", 15), ("30 sec", 30), ("60 sec", 60), ("5 min", 300), ("10 min", 600))
        for c_lbl, _ in self._cycle_opts:
            self.fx_cycle_cb.addItem(c_lbl)
        cur_sec = int(self.state.get("rgb_cycle_sec", 30))
        c_idx = next((i for i, (_, s) in enumerate(self._cycle_opts) if s == cur_sec), 1)
        self.fx_cycle_cb.setCurrentIndex(c_idx)
        self.fx_cycle_cb.setFixedWidth(86)
        def _on_cycle_sec(idx: int):
            if 0 <= idx < len(self._cycle_opts):
                self.state["rgb_cycle_sec"] = int(self._cycle_opts[idx][1])
                save_state(self.state)
        self.fx_cycle_cb.currentIndexChanged.connect(_on_cycle_sec)
        is_cyc = (cur_fx == "cycle_all")
        self.fx_cycle_lbl.setVisible(is_cyc)
        self.fx_cycle_cb.setVisible(is_cyc)

        fx_row.addWidget(fx_lbl)
        fx_row.addWidget(self.fx_mode_cb)
        fx_row.addSpacing(8)
        fx_row.addWidget(self.fx_cycle_lbl)
        fx_row.addWidget(self.fx_cycle_cb)
        fx_row.addStretch(1)
        fxl.addLayout(fx_row)

        spd_row = QHBoxLayout()
        spd_lbl = QLabel("Effect Speed:")
        spd_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.fx_spd_sl = QSlider(Qt.Orientation.Horizontal)
        self.fx_spd_sl.setRange(10, 100)
        spd_v = int(self.state.get("rgb_effect_speed", 50))
        self.fx_spd_sl.setValue(spd_v)
        self.fx_spd_val = QLabel(f"{spd_v}%")
        self.fx_spd_val.setFixedWidth(44)
        self.fx_spd_val.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self._fx_debounce_tmr = QTimer(self)
        self._fx_debounce_tmr.setSingleShot(True)
        def _apply_debounced_fx():
            save_state(self.state)
            if self.state.get("rgb_effect_mode", "static") == "static":
                threading.Thread(target=self.push_rgb_now, daemon=True).start()
            else:
                threading.Thread(target=self.push_hw_effect_now, daemon=True).start()
        self._fx_debounce_tmr.timeout.connect(_apply_debounced_fx)

        def _on_fx_spd(v: int):
            self.state["rgb_effect_speed"] = int(v)
            self.fx_spd_val.setText(f"{int(v)}%")
            self._fx_debounce_tmr.start(250)
        self.fx_spd_sl.valueChanged.connect(_on_fx_spd)
        self.fx_spd_sl.sliderReleased.connect(lambda: self._fx_debounce_tmr.start(10))
        spd_row.addWidget(spd_lbl)
        spd_row.addWidget(self.fx_spd_sl, 1)
        spd_row.addWidget(self.fx_spd_val)
        fxl.addLayout(spd_row)

        fbr_row = QHBoxLayout()
        fbr_lbl = QLabel("Effect Brightness:")
        fbr_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.fx_br_sl = QSlider(Qt.Orientation.Horizontal)
        self.fx_br_sl.setRange(0, 100)
        fbr_v = int(self.state.get("rgb_effect_brightness", 100))
        self.fx_br_sl.setValue(fbr_v)
        self.fx_br_val = QLabel(f"{fbr_v}%")
        self.fx_br_val.setFixedWidth(44)
        self.fx_br_val.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        def _on_fx_br(v: int):
            self.state["rgb_effect_brightness"] = int(v)
            self.fx_br_val.setText(f"{int(v)}%")
            self._fx_debounce_tmr.start(250)
        self.fx_br_sl.valueChanged.connect(_on_fx_br)
        self.fx_br_sl.sliderReleased.connect(lambda: self._fx_debounce_tmr.start(10))
        fbr_row.addWidget(fbr_lbl)
        fbr_row.addWidget(self.fx_br_sl, 1)
        fbr_row.addWidget(self.fx_br_val)
        fxl.addLayout(fbr_row)

        rev_row = QHBoxLayout()
        rev_row.setSpacing(10)
        rev_lbl = QLabel("Reverse Direction:")
        rev_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#cbd5e1;background:transparent")
        rev_row.addWidget(rev_lbl)
        rev_map = self.state.setdefault("rack_reverse", {})
        self.rack_rev_chks = []
        rev_labels = ("Rack 1", "Rack 2", "Rack 3", "TL 1", "TL 2")
        for r_i, r_lbl in enumerate(rev_labels):
            chk = QCheckBox(r_lbl)
            chk.setChecked(bool(rev_map.get(str(r_i), False)))
            chk.setStyleSheet("color:#38bdf8;font-weight:bold;font-size:12px;background:transparent")
            def _on_rev(checked: bool, idx=r_i):
                self.state.setdefault("rack_reverse", {})[str(idx)] = bool(checked)
                save_state(self.state)
                if self.state.get("rgb_effect_mode", "static") != "static":
                    threading.Thread(target=self.push_hw_effect_now, daemon=True).start()
            chk.toggled.connect(_on_rev)
            rev_row.addWidget(chk)
            self.rack_rev_chks.append(chk)
        rev_row.addStretch(1)
        fxl.addLayout(rev_row)

        lay.addWidget(fx_box)

        sw = QGroupBox("3-Way Fan Lighting Switch (Direct RF)")
        swl = QVBoxLayout(sw)
        self.bg, self.radios = QButtonGroup(self), {}
        opts = (
            ("Pass-Through Preset", "windows_hold", 0, 0),
            ("Inner OFF   (Trim Ring Off)", "off_inner", 0, 1),
            ("All Zones ON (Center + Inner + Outer)", "all_on", 1, 0),
            ("Outer OFF   (Side Mirrors Off)", "off_outer", 1, 1),
            ("Center OFF  (Fan Blades Off)", "off_center", 2, 0),
            ("Both Inner and Outer Off", "off_inner_outer", 2, 1),
        )
        rb_qss = (
            "QRadioButton{spacing:8px;padding:3px;font-size:13px;color:#e2e8f0;background:transparent} "
            "QRadioButton::indicator{width:15px;height:15px;border-radius:8px;border:2px solid #ca8a04;background:#0f172a} "
            "QRadioButton::indicator:checked{background:#eab308;border:2px solid #fde047}"
        )
        sw_grid = QGridLayout()
        sw_grid.setContentsMargins(0, 0, 0, 0)
        sw_grid.setHorizontalSpacing(8)
        sw_grid.setVerticalSpacing(4)
        sw_grid.setColumnStretch(0, 1)
        sw_grid.setColumnStretch(1, 0)
        sw_grid.setColumnStretch(2, 1)
        for idx, (lbl, val, row_i, col_i) in enumerate(opts):
            rb = QRadioButton(lbl)
            rb.setStyleSheet(rb_qss)
            rb.setChecked(self.state.get("mode", "windows_hold") == val)
            rb.toggled.connect(lambda chk, v=val: (self._clear_fan_lights_off_for_all_on() if v == "all_on" else None, self.on_mode(v)) if chk else None)
            self.bg.addButton(rb, idx)
            sw_grid.addWidget(rb, row_i, col_i)
            self.radios[val] = rb
        self.fan_lights_off_chk = QCheckBox("Fan Lights Off")
        self.fan_lights_off_chk.setChecked(bool(self.state.get("fan_lights_off", False)))
        self.fan_lights_off_chk.setStyleSheet(
            "QCheckBox{spacing:8px;padding:3px;font-size:13px;font-weight:bold;color:#facc15;background:transparent} "
            "QCheckBox::indicator{width:15px;height:15px;border-radius:3px;border:2px solid #ca8a04;background:#0f172a} "
            "QCheckBox::indicator:checked{background:#eab308;border:2px solid #fde047}"
        )
        self.fan_lights_off_chk.toggled.connect(self.on_fan_lights_off_toggled)
        sw_grid.addWidget(self.fan_lights_off_chk, 0, 2)
        swl.addLayout(sw_grid)
        self.tl_chk = QCheckBox("TL Rear Fan Lighting ON (Uncheck to turn TL frame LEDs OFF)")
        self.tl_chk.setChecked(bool(self.state.get("tl_enabled", True)))
        self.tl_chk.setStyleSheet("color:#38bdf8;font-weight:bold;margin-top:6px;background:transparent")
        self.tl_chk.toggled.connect(self.on_tl_toggle)
        swl.addWidget(self.tl_chk)
        tl_col_row = QHBoxLayout()
        tl_col_lbl = QLabel("TL Rear Frame Ring Color:")
        tl_col_lbl.setStyleSheet("color:#cbd5e1;font-size:12px;background:transparent")
        r_t, g_t, b_t = self.state.get("tl_ring_color", list((0, 180, 255)))
        hx_t = f"#{r_t:02x}{g_t:02x}{b_t:02x}".upper()
        self.tl_col_btn = QPushButton(hx_t)
        self.tl_col_btn.setFixedWidth(100)
        self.tl_col_btn.setStyleSheet(f"background:{hx_t};color:{'#000' if (r_t+g_t+b_t)>380 else '#fff'}")
        self.tl_col_btn.clicked.connect(self.pick_tl_color)
        tl_col_row.addWidget(tl_col_lbl)
        tl_col_row.addWidget(self.tl_col_btn)
        tl_col_row.addStretch(1)
        swl.addLayout(tl_col_row)
        tl_br_row = QHBoxLayout()
        tl_br_lbl = QLabel("TL Rear Frame Brightness:")
        tl_br_lbl.setStyleSheet("color:#cbd5e1;font-size:12px;background:transparent")
        self.tl_br_sl = QSlider(Qt.Orientation.Horizontal)
        self.tl_br_sl.setRange(0, 100)
        br_v = int(self.state.get("tl_ring_brightness", 100))
        self.tl_br_sl.setValue(br_v)
        self.tl_br_sl.setFixedWidth(160)
        self.tl_br_val = QLabel(f"{br_v}%")
        self.tl_br_val.setFixedWidth(42)
        self.tl_br_val.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self.tl_br_sl.valueChanged.connect(self.on_tl_brightness)
        tl_br_row.addWidget(tl_br_lbl)
        tl_br_row.addWidget(self.tl_br_sl)
        tl_br_row.addWidget(self.tl_br_val)
        tl_br_row.addStretch(1)
        swl.addLayout(tl_br_row)
        lay.addWidget(sw)
        aio_box = QGroupBox("HydroShift II LCD Ring")
        aiol = QHBoxLayout(aio_box)
        self.aio_chk = QCheckBox("Ring Lighting ON")
        self.aio_chk.setChecked(bool(self.state.get("aio_ring_enabled", True)))
        self.aio_chk.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self.aio_chk.toggled.connect(self.on_aio_toggle)
        r_a, g_a, b_a = self.state.get("aio_ring_color", list((0, 180, 255)))
        hx_a = f"#{r_a:02x}{g_a:02x}{b_a:02x}".upper()
        self.aio_btn = QPushButton(hx_a)
        self.aio_btn.setFixedWidth(100)
        self.aio_btn.setStyleSheet(f"background:{hx_a};color:{'#000' if (r_a+g_a+b_a)>380 else '#fff'}")
        self.aio_btn.clicked.connect(self.pick_aio_color)
        aiol.addWidget(self.aio_chk)
        aiol.addStretch()
        aiol.addWidget(self.aio_btn)
        lay.addWidget(aio_box)
        cb = QGroupBox("Active Zone Colors")
        cbl = QVBoxLayout(cb)
        self.swatches = {}
        for sc, desc in (("Center", "Center (Fan Blades)"), ("Inner", "Inner (Trim)"), ("Outer", "Outer (Side Mirrors)")):
            r = QHBoxLayout()
            l = QLabel(desc); l.setStyleSheet("font-size:13px;background:transparent")
            r0, g0, b0 = self.state["colors"].get(sc)
            hx = f"#{r0:02x}{g0:02x}{b0:02x}".upper()
            btn = QPushButton(hx); btn.setFixedWidth(100)
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (r0+g0+b0)>380 else '#fff'}")
            btn.clicked.connect(lambda _=False, s=sc: self.pick_color(s))
            r.addWidget(l); r.addStretch(); r.addWidget(btn)
            cbl.addLayout(r); self.swatches[sc] = btn
        wp_btn = QPushButton("Save Current Colors as Preset")
        wp_btn.setStyleSheet("background:#334155;color:#38bdf8;margin-top:4px")
        wp_btn.clicked.connect(self.save_windows_preset)
        cbl.addWidget(wp_btn)
        lay.addWidget(cb)

        pf_box = QGroupBox("Per-Fan Individual RGB (Fans 1–11)")
        pfl = QVBoxLayout(pf_box)
        pfl.setSpacing(8)
        self.pf_enable_chk = QCheckBox("Enable Per-Fan Custom Colors (Override Global Zone Colors)")
        self.pf_enable_chk.setChecked(bool(self.state.get("per_fan_rgb_enabled", False)))
        self.pf_enable_chk.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self.pf_enable_chk.toggled.connect(self.on_per_fan_toggle)
        pfl.addWidget(self.pf_enable_chk)

        sel_row = QHBoxLayout()
        sel_lbl = QLabel("Select Individual Fan:")
        sel_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#e2e8f0;background:transparent")
        self.pf_fan_cb = QComboBox()
        self.pf_fan_cb.addItems([f"Fan {i}" for i in range(1, 12)])
        self.pf_fan_cb.setFixedWidth(150)
        self.pf_fan_cb.currentIndexChanged.connect(self._refresh_per_fan_swatches)
        cp_all_btn = QPushButton("Copy to All 11 Fans")
        cp_all_btn.setStyleSheet("QPushButton{background:#263042;color:#e2e8f0;border:1px solid #4b5563;padding:5px 12px;border-radius:5px;font-size:11px;font-weight:bold}QPushButton:hover{background:#334155;border-color:#38bdf8}")
        cp_all_btn.clicked.connect(self.copy_per_fan_to_all)
        self.pf_id_btn = QPushButton("Identify Fan")
        self.pf_id_btn.setStyleSheet("background:#0284c7;color:#fff;font-weight:bold;padding:5px 12px;border-radius:5px;font-size:11px")
        self.pf_id_btn.clicked.connect(self.identify_individual_fan)
        sel_row.addWidget(sel_lbl)
        sel_row.addWidget(self.pf_fan_cb)
        sel_row.addWidget(self.pf_id_btn)
        sel_row.addStretch(1)
        sel_row.addWidget(cp_all_btn)
        pfl.addLayout(sel_row)

        self.pf_swatches = {}
        for sc, desc in (("Center", "Fan (Center Blades)"), ("Inner", "Trim (Inner Ring)"), ("Outer", "Sides (Outer Mirrors)")):
            r = QHBoxLayout()
            l = QLabel(desc)
            l.setStyleSheet("font-size:13px;background:transparent")
            btn = QPushButton("#00B4FF")
            btn.setFixedWidth(100)
            btn.clicked.connect(lambda _=False, s=sc: self.pick_per_fan_color(s))
            r.addWidget(l)
            r.addStretch()
            r.addWidget(btn)
            pfl.addLayout(r)
            self.pf_swatches[sc] = btn

        self._refresh_per_fan_swatches()
        lay.addWidget(pf_box)
        lay.addStretch()
        return pg

    def on_fx_mode_changed(self, idx: int):
        if 0 <= idx < len(self._fx_modes):
            label, key = self._fx_modes[idx]
            self.state["rgb_effect_mode"] = key
            self._cycle_idx = 0
            self._cycle_last_switch = time.monotonic()
            if hasattr(self, "fx_cycle_lbl") and hasattr(self, "fx_cycle_cb"):
                self.fx_cycle_lbl.setVisible(key == "cycle_all")
                self.fx_cycle_cb.setVisible(key == "cycle_all")
            save_state(self.state)
            self.show_status(f"Lighting Effect set to: {label}")
            if key == "static":
                threading.Thread(target=self.push_rgb_now, daemon=True).start()
            else:
                threading.Thread(target=self.push_hw_effect_now, daemon=True).start()

    def _compute_fx_frame_for_fans(self, fx_key: str, phase: float, total_fans: int, mode: str):
        import colorsys, math
        def _hsv(h: float, s: float = 1.0, v: float = 1.0):
            r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
            return list((int(round(r * 255)), int(round(g * 255)), int(round(b * 255))))

        base_cols = self.state.get("colors", dict(Center=list((0, 180, 255)), Inner=list((0, 180, 255)), Outer=list((0, 180, 255))))
        c_base = base_cols.get("Center", list((0, 180, 255)))
        o_base = base_cols.get("Outer", list((255, 40, 180)))
        out = []
        n = max(1, total_fans)
        for f_i in range(n):
            frac = f_i / float(n)
            if fx_key == "rainbow_wave":
                c = _hsv(phase + frac)
                i = _hsv(phase + frac + 0.08)
                o = _hsv(phase + frac + 0.16)
            elif fx_key == "soft_rainbow":
                c = [int(v * 0.80 + 48) for v in _hsv(phase * 0.7 + frac * 0.85)]
                i = [int(v * 0.80 + 48) for v in _hsv(phase * 0.7 + frac * 0.85 + 0.12)]
                o = [int(v * 0.80 + 48) for v in _hsv(phase * 0.7 + frac * 0.85 + 0.24)]
            elif fx_key == "moody_rainbow":
                c = [int(v * 0.65 + 90) for v in _hsv(phase * 0.5 + frac * 0.5)]
                i = [int(v * 0.65 + 90) for v in _hsv(phase * 0.5 + frac * 0.5 + 0.06)]
                o = [int(v * 0.65 + 90) for v in _hsv(phase * 0.5 + frac * 0.5 + 0.12)]
            elif fx_key == "rainbow_swirl":
                c = _hsv(phase + frac * 0.5)
                i = _hsv(phase + frac * 0.5 + 0.33)
                o = _hsv(phase + frac * 0.5 + 0.66)
            elif fx_key == "spectrum_cycle":
                col = _hsv(phase)
                c, i, o = list(col), list(col), list(col)
            elif fx_key == "breathing":
                pulse = 0.15 + 0.85 * (0.5 * (1.0 + math.sin(phase * 2.0 * math.pi)))
                ent = self._get_per_fan_entry(min(11, f_i + 1)) if self.state.get("per_fan_rgb_enabled", False) else base_cols
                sc = lambda rgb: list((int(round(x * pulse)) for x in rgb))
                c, i, o = sc(ent["Center"]), sc(ent["Inner"]), sc(ent["Outer"])
            elif fx_key == "meteor_chase":
                head = (phase * n) % n
                dist = (head - f_i) % n
                bright = max(0.08, math.exp(-dist * 1.15))
                sc = lambda rgb: list((int(round(x * bright)) for x in rgb))
                c, i, o = sc(c_base), sc(base_cols.get("Inner", c_base)), sc(o_base)
            elif fx_key == "neon_pulse":
                palette = (list((0, 240, 255)), list((255, 32, 176)), list((255, 239, 0)))
                idx0 = int((phase * 3.0 + f_i) % 3)
                c = palette[idx0]
                i = palette[(idx0 + 1) % 3]
                o = palette[(idx0 + 2) % 3]
            else:
                mix = 0.5 * (1.0 + math.sin((phase + frac) * 2.0 * math.pi))
                blend = list((int(round(c_base[k] * (1.0 - mix) + o_base[k] * mix)) for k in range(3)))
                inv = list((int(round(o_base[k] * (1.0 - mix) + c_base[k] * mix)) for k in range(3)))
                c, i, o = blend, inv, blend
            out.append(dict(
                Center=list((0, 0, 0)) if (self.state.get("fan_lights_off") or mode == "off_center") else c,
                Inner=list((0, 0, 0)) if mode in ("off_inner", "off_inner_outer") else i,
                Outer=list((0, 0, 0)) if mode in ("off_outer", "off_inner_outer") else o,
            ))
        return out

    @staticmethod
    def _lconnect_wheel_7bit(pos_24: float):
        # Exact 24-step 7-bit (0..127, multiples of 16) triangle wheel from Windows L-Connect 3 pcap5_1.pcapng
        p = (pos_24 % 24.0)
        seg = int(p // 8.0)
        rem = p - seg * 8.0
        up = min(127, int(round(rem * 16.0)))
        dn = max(0, 127 - int(round(rem * 16.0)))
        if seg == 0:
            return [dn, up, 0]
        elif seg == 1:
            return [0, dn, up]
        else:
            return [up, 0, dn]

    def _build_exact_24f_slinf_seq(self, fx_key: str, fcnt: int, fan_offset: int, total_fans: int, mode: str, reverse: bool = False) -> bytes:
        import math
        num_frames = 24
        base_cols = self.state.get("colors", dict(Center=list((0, 180, 255)), Inner=list((0, 180, 255)), Outer=list((0, 180, 255))))
        # Scale user RGB colors into 7-bit (0..127) hardware range so receiver never overflows!
        c_b = [min(127, int(round(x * 127.0 / 255.0))) for x in base_cols.get("Center", list((0, 180, 255)))]
        i_b = [min(127, int(round(x * 127.0 / 255.0))) for x in base_cols.get("Inner", c_b)]
        o_b = [min(127, int(round(x * 127.0 / 255.0))) for x in base_cols.get("Outer", list((255, 40, 180)))]
        n_tot = max(1, total_fans)
        raw_seq = bytearray()
        for f_idx in range(num_frames):
            for local_i in range(fcnt):
                eff_local_i = (fcnt - 1 - local_i) if reverse else local_i
                g_i = fan_offset + eff_local_i
                fan = [[0, 0, 0]] * 44
                if fx_key == "soft_rainbow":
                    def _interp_soft(ph):
                        p0 = int(ph) % 24
                        p1 = (p0 + 1) % 24
                        fr = ph - int(ph)
                        c0 = self._lconnect_wheel_7bit(p0)
                        c1 = self._lconnect_wheel_7bit(p1)
                        rgb = [c0[k] * (1.0 - fr) + c1[k] * fr for k in range(3)]
                        # Keep pure reds rich (no green washout) while softening cyan/blue/violet
                        lift = 0.08 if rgb[0] > (rgb[1] + rgb[2]) else 0.16
                        mx = max(1.0, max(rgb))
                        return [min(127, int((rgb[k] + (mx - rgb[k]) * lift) * 0.85)) for k in range(3)]
                    fan_phase = (f_idx + g_i * 5.5) % 24.0
                    ring_col = _interp_soft(fan_phase)
                    for b_i in range(8):
                        fan[b_i] = _interp_soft(fan_phase + 2.0 + b_i * 0.6)
                    for idx in (*range(8, 18), *range(26, 36)):
                        fan[idx] = ring_col
                    for idx in (*range(18, 26), *range(36, 44)):
                        fan[idx] = ring_col
                elif fx_key == "moody_rainbow":
                    fan_phase = (f_idx + g_i * 3.0) % 24.0
                    ring_col = [min(127, int(v * 0.62 + 48)) for v in self._lconnect_wheel_7bit(fan_phase)]
                    for b_i in range(8):
                        bc = self._lconnect_wheel_7bit((fan_phase + 2.5 + b_i * 0.5) % 24.0)
                        fan[b_i] = [min(127, int(v * 0.62 + 48)) for v in bc]
                    for idx in (*range(8, 18), *range(26, 36)):
                        fan[idx] = ring_col
                    for idx in (*range(18, 26), *range(36, 44)):
                        fan[idx] = ring_col
                elif fx_key == "rainbow_wave":
                    # Exact L-Connect 3 Rainbow Wave: 6-step (96-unit) phase shift per fan + rotating center blades!
                    fan_phase = (f_idx + g_i * 6.0) % 24.0
                    ring_col = self._lconnect_wheel_7bit(fan_phase)
                    for b_i in range(8):
                        fan[b_i] = self._lconnect_wheel_7bit((fan_phase + 5.0 + b_i) % 24.0)
                    for idx in (*range(8, 18), *range(26, 36)):
                        fan[idx] = ring_col
                    for idx in (*range(18, 26), *range(36, 44)):
                        fan[idx] = ring_col
                elif fx_key == "rainbow_swirl":
                    fan_phase = (f_idx + g_i * 4.0) % 24.0
                    spin_dir = -1.0 if reverse else 1.0
                    for b_i in range(8):
                        fan[b_i] = self._lconnect_wheel_7bit((fan_phase + spin_dir * b_i * 3.0) % 24.0)
                    for k, idx in enumerate((*range(8, 18), *range(26, 36))):
                        fan[idx] = self._lconnect_wheel_7bit((fan_phase + k * 1.2) % 24.0)
                    for k, idx in enumerate((*range(18, 26), *range(36, 44))):
                        fan[idx] = self._lconnect_wheel_7bit((fan_phase + 12.0 + k * 1.5) % 24.0)
                elif fx_key == "spectrum_cycle":
                    col = self._lconnect_wheel_7bit(f_idx)
                    for idx in range(44):
                        fan[idx] = col
                elif fx_key == "breathing":
                    pulse = 0.12 + 0.88 * (0.5 * (1.0 - math.cos((f_idx / 24.0) * 2.0 * math.pi)))
                    cc = [int(round(x * pulse)) for x in c_b]
                    ic = [int(round(x * pulse)) for x in i_b]
                    oc = [int(round(x * pulse)) for x in o_b]
                    for idx in range(0, 8): fan[idx] = cc
                    for idx in (*range(8, 18), *range(26, 36)): fan[idx] = ic
                    for idx in (*range(18, 26), *range(36, 44)): fan[idx] = oc
                elif fx_key == "meteor_chase":
                    head = (f_idx / 24.0) * n_tot
                    dist = (head - g_i) % n_tot
                    br = max(0.06, math.exp(-dist * 1.25))
                    cc = [int(round(x * br)) for x in c_b]
                    ic = [int(round(x * br)) for x in i_b]
                    oc = [int(round(x * br)) for x in o_b]
                    for idx in range(0, 8): fan[idx] = cc
                    for idx in (*range(8, 18), *range(26, 36)): fan[idx] = ic
                    for idx in (*range(18, 26), *range(36, 44)): fan[idx] = oc
                elif fx_key == "neon_pulse":
                    pal = ([0, 120, 127], [127, 16, 88], [127, 120, 0])
                    i0 = int((f_idx // 8 + g_i) % 3)
                    for idx in range(0, 8): fan[idx] = pal[i0]
                    for idx in (*range(8, 18), *range(26, 36)): fan[idx] = pal[(i0 + 1) % 3]
                    for idx in (*range(18, 26), *range(36, 44)): fan[idx] = pal[(i0 + 2) % 3]
                else:  # dual_tone
                    mix = 0.5 * (1.0 - math.cos(((f_idx / 24.0) + (g_i / float(n_tot))) * 2.0 * math.pi))
                    bl = [int(round(c_b[k] * (1.0 - mix) + o_b[k] * mix)) for k in range(3)]
                    iv = [int(round(o_b[k] * (1.0 - mix) + c_b[k] * mix)) for k in range(3)]
                    for idx in range(0, 8): fan[idx] = bl
                    for idx in (*range(8, 18), *range(26, 36)): fan[idx] = iv
                    for idx in (*range(18, 26), *range(36, 44)): fan[idx] = bl

                if self.state.get("fan_lights_off") or mode == "off_center":
                    for idx in range(0, 8): fan[idx] = [0, 0, 0]
                if mode in ("off_inner", "off_inner_outer"):
                    for idx in (*range(8, 18), *range(26, 36)): fan[idx] = [0, 0, 0]
                if mode in ("off_outer", "off_inner_outer"):
                    for idx in (*range(18, 26), *range(36, 44)): fan[idx] = [0, 0, 0]
                br_scale = _tl_ring_br_scale(self.state.get("rgb_effect_brightness", 100))
                for px in fan:
                    raw_seq.extend((int(round(px[0] * br_scale)), int(round(px[1] * br_scale)), int(round(px[2] * br_scale))))
        return bytes(raw_seq)

    def push_hw_effect_now(self):
        if not hasattr(self, "_hw_fx_lock"):
            self._hw_fx_lock = threading.Lock()
        if not self._hw_fx_lock.acquire(blocking=False):
            return
        try:
            self._push_hw_effect_locked()
        finally:
            self._hw_fx_lock.release()

    def _active_anim_fx_key(self) -> str:
        fx_key = self.state.get("rgb_effect_mode", "static")
        if fx_key == "cycle_all":
            seq = ("rainbow_wave", "soft_rainbow", "moody_rainbow", "rainbow_swirl", "spectrum_cycle", "breathing", "meteor_chase", "neon_pulse", "dual_tone")
            return seq[getattr(self, "_cycle_idx", 0) % len(seq)]
        return fx_key

    def _push_hw_effect_locked(self):
        fx_key = self._active_anim_fx_key()
        if fx_key == "static":
            self.push_rgb_now()
            return
        devs = self.engine.devices or self.engine.poll_devices()
        if not devs:
            return
        from engine import build_tl_frame
        mode = self.state.get("mode", "windows_hold")
        spd = max(10, min(100, int(self.state.get("rgb_effect_speed", 50))))
        # Exact Windows L-Connect 3 inv_ticks range around 48..60 (0x30..0x3c) at 50%, 96 slow -> 20 fast
        inv_ticks = int(round(96 - ((spd - 10) / 90.0) * 76))
        if fx_key in ("soft_rainbow", "moody_rainbow"):
            inv_ticks = min(650, int(round(inv_ticks * 3.2)))
        num_frames = 24
        slinf_macs = [m for m, d in sorted(devs.items()) if not d.get("is_aio") and m != "cf:a5:87:e5:66:e1"]
        counts = [min(4, max(1, int(devs[m].get("fan_count", 3)))) for m in slinf_macs]
        tot = max(1, sum(counts))
        tl_en = bool(self.state.get("tl_enabled", True))
        tl_br = _tl_ring_br_scale(self.state.get("tl_ring_brightness", 100))

        off = 0
        rev_map = self.state.get("rack_reverse", {})
        sync_all = bool(self.state.get("rgb_sync_racks", False))
        for rack_i, (mac_s, fcnt) in enumerate(zip(slinf_macs, counts)):
            is_rev = bool(rev_map.get(str(rack_i), False))
            r_off = 0 if sync_all else off
            r_tot = fcnt if sync_all else tot
            raw_seq = self._build_exact_24f_slinf_seq(fx_key, fcnt, r_off, r_tot, mode, reverse=is_rev)
            off += fcnt
            self.engine.set_zone_rgb(
                mac_s, [0, 0, 0], [0, 0, 0], [0, 0, 0],
                tl_enabled=tl_en, tl_brightness=tl_br,
                raw_frames=raw_seq, frame_count=num_frames, inv_ticks=inv_ticks,
            )

        if "cf:a5:87:e5:66:e1" in devs:
            fcnt_tl = min(4, max(1, int(devs["cf:a5:87:e5:66:e1"].get("fan_count", 1))))
            tl_seq = bytearray()
            for raw_f_idx in range(num_frames):
                for tl_i in range(fcnt_tl):
                    tl_rev = bool(rev_map.get(str(3 + min(1, tl_i)), False))
                    eff_f = ((num_frames - raw_f_idx) % num_frames) if tl_rev else raw_f_idx
                    w = self._lconnect_wheel_7bit((eff_f + tl_i * 6.0) % num_frames)
                    col = [int(round(x * 255.0 / 127.0)) for x in w] if tl_en else [0, 0, 0]
                    tl_seq.extend(build_tl_frame(1, col, tl_br if tl_en else 0.0))
            self.engine.set_zone_rgb(
                "cf:a5:87:e5:66:e1", [0, 0, 0], [0, 0, 0], [0, 0, 0],
                tl_enabled=tl_en, tl_brightness=tl_br,
                raw_frames=bytes(tl_seq), frame_count=num_frames, inv_ticks=inv_ticks,
            )

    def _rgb_anim_loop(self):
        time.sleep(1.2)
        last_key = None
        last_spd = None
        last_br = None
        self._cycle_idx = 0
        self._cycle_last_switch = time.monotonic()
        while not self.stop_flag:
            raw_mode = self.state.get("rgb_effect_mode", "static")
            spd = int(self.state.get("rgb_effect_speed", 50))
            br_now = int(self.state.get("rgb_effect_brightness", 100))
            if raw_mode == "static" or getattr(self, "_identifying_fan", False):
                last_key = raw_mode
                time.sleep(0.4)
                continue
            now_m = time.monotonic()
            if raw_mode == "cycle_all":
                cyc_sec = max(5, int(self.state.get("rgb_cycle_sec", 30)))
                if (now_m - getattr(self, "_cycle_last_switch", 0.0)) >= cyc_sec:
                    self._cycle_idx = (getattr(self, "_cycle_idx", 0) + 1) % 7
                    self._cycle_last_switch = now_m
            eff_key = self._active_anim_fx_key()
            if eff_key != last_key or spd != last_spd or br_now != last_br:
                try:
                    if self.engine.devices:
                        self.push_hw_effect_now()
                        last_key = eff_key
                        last_spd = spd
                        last_br = br_now
                except Exception:
                    pass
            time.sleep(0.4)

    def _get_per_fan_entry(self, fan_num: int) -> dict:
        pf_map = self.state.setdefault("per_fan_colors", {})
        k = str(fan_num)
        base = self.state.get("colors", dict(Center=list((0, 180, 255)), Inner=list((0, 180, 255)), Outer=list((0, 180, 255))))
        if k not in pf_map or not isinstance(pf_map[k], dict):
            pf_map[k] = {
                "Center": list(base.get("Center", [0, 180, 255])),
                "Inner": list(base.get("Inner", [0, 180, 255])),
                "Outer": list(base.get("Outer", [0, 180, 255])),
            }
        return pf_map[k]

    def _refresh_per_fan_swatches(self):
        if not hasattr(self, "pf_swatches") or not hasattr(self, "pf_fan_cb"):
            return
        fan_num = self.pf_fan_cb.currentIndex() + 1
        entry = self._get_per_fan_entry(fan_num)
        for sc, btn in self.pf_swatches.items():
            r0, g0, b0 = entry.get(sc, [0, 180, 255])
            hx = f"#{r0:02x}{g0:02x}{b0:02x}".upper()
            btn.setText(hx)
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (r0+g0+b0)>380 else '#fff'}")

    def on_per_fan_toggle(self, checked: bool):
        self.state["per_fan_rgb_enabled"] = bool(checked)
        save_state(self.state)
        self.push_rgb_now()

    def pick_per_fan_color(self, zone: str):
        fan_num = self.pf_fan_cb.currentIndex() + 1
        entry = self._get_per_fan_entry(fan_num)
        cur = QColor(*entry.get(zone, [0, 180, 255]))
        col = QColorDialog.getColor(cur, self, f"Fan {fan_num} — {zone} Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if not col.isValid():
            return
        entry[zone] = [col.red(), col.green(), col.blue()]
        self.state["per_fan_rgb_enabled"] = True
        if hasattr(self, "pf_enable_chk"):
            self.pf_enable_chk.setChecked(True)
        save_state(self.state)
        self._refresh_per_fan_swatches()
        self.push_rgb_now()

    def copy_per_fan_to_all(self):
        fan_num = self.pf_fan_cb.currentIndex() + 1
        src = self._get_per_fan_entry(fan_num)
        for idx in range(1, 12):
            self.state.setdefault("per_fan_colors", {})[str(idx)] = {
                "Center": list(src["Center"]),
                "Inner": list(src["Inner"]),
                "Outer": list(src["Outer"]),
            }
        self.state["per_fan_rgb_enabled"] = True
        if hasattr(self, "pf_enable_chk"):
            self.pf_enable_chk.setChecked(True)
        save_state(self.state)
        self.push_rgb_now()
        self.show_status(f"Copied Fan {fan_num} colors to all 11 fans ✓")

    def identify_individual_fan(self):
        fan_num = self.pf_fan_cb.currentIndex() + 1
        devs = self.engine.devices or self.engine.poll_devices()
        slinf_macs = [m for m, d in sorted(devs.items()) if not d.get("is_aio") and m != "cf:a5:87:e5:66:e1"]
        if not slinf_macs:
            self.show_status("No wireless SL-Infinity fan groups detected")
            return
        self.pf_id_btn.setEnabled(False)
        box = {"done": False, "i": 0}
        frames = ("💡", "✨", "💡", "✨")
        self.show_status(f"Highlighting individual Fan {fan_num} in solid bright blue...", 5000)
        def _flash():
            try:
                blue = list((0, 170, 255))
                mode = self.state.get("mode", "windows_hold")
                cols = self.state.get("windows_colors", self.state["colors"]) if mode == "windows_hold" else self.state["colors"]
                _flo = bool(self.state.get("fan_lights_off", False))
                base_c = list((0, 0, 0)) if (_flo or mode == "off_center") else list(cols["Center"])
                base_i = list((0, 0, 0)) if mode in ("off_inner", "off_inner_outer") else list(cols["Inner"])
                base_o = list((0, 0, 0)) if mode in ("off_outer", "off_inner_outer") else list(cols["Outer"])
                use_pf = bool(self.state.get("per_fan_rgb_enabled", False))
                tl_en = bool(self.state.get("tl_enabled", True))
                tl_col = self.state.get("tl_ring_color")
                tl_br = _tl_ring_br_scale(self.state.get("tl_ring_brightness", 100))

                def _push_highlight():
                    offset = 0
                    for mac_s in slinf_macs:
                        fcnt = min(4, max(1, int(devs[mac_s].get("fan_count", 3))))
                        zones = []
                        for local_i in range(fcnt):
                            g_num = offset + local_i + 1
                            if g_num == fan_num:
                                zones.append(dict(Center=blue, Inner=blue, Outer=blue))
                            elif use_pf:
                                ent = self._get_per_fan_entry(min(11, g_num))
                                zones.append(dict(
                                    Center=list((0, 0, 0)) if (_flo or mode == "off_center") else list(ent["Center"]),
                                    Inner=list((0, 0, 0)) if mode in ("off_inner", "off_inner_outer") else list(ent["Inner"]),
                                    Outer=list((0, 0, 0)) if mode in ("off_outer", "off_inner_outer") else list(ent["Outer"]),
                                ))
                            else:
                                zones.append(dict(Center=base_c, Inner=base_i, Outer=base_o))
                        self.engine.set_zone_rgb(
                            mac_s, base_c, base_i, base_o,
                            tl_enabled=tl_en,
                            tl_color=tl_col,
                            tl_brightness=tl_br,
                            per_fan_zones=zones,
                        )
                        offset += fcnt

                _push_highlight()
                time.sleep(0.25)
                _push_highlight()
                time.sleep(2.5)
            finally:
                try:
                    self.push_rgb_now()
                except Exception:
                    pass
                box["done"] = True
        tmr = QTimer(self)
        def _tick():
            if box["done"]:
                tmr.stop()
                self.pf_id_btn.setEnabled(True)
                self.pf_id_btn.setText("Identify Fan")
                self.show_status(f"Finished identifying Fan {fan_num} ✓")
                return
            idx = box["i"]
            box["i"] = idx + 1
            self.pf_id_btn.setText(f"{frames[idx % 4]} Lighting...")
        tmr.timeout.connect(_tick)
        _tick()
        tmr.start(250)
        threading.Thread(target=_flash, daemon=True).start()

    def _build_per_fan_slice_for_mac(self, devs: dict, mac_str: str, mode: str):
        if not self.state.get("per_fan_rgb_enabled", False):
            return None
        slinf_macs = [m for m, d in sorted(devs.items()) if not d.get("is_aio") and m != "cf:a5:87:e5:66:e1"]
        if mac_str not in slinf_macs:
            return None
        offset = 0
        for m in slinf_macs:
            if m == mac_str:
                break
            offset += min(4, max(1, int(devs[m].get("fan_count", 3))))
        fcnt = min(4, max(1, int(devs[mac_str].get("fan_count", 3))))
        zones = []
        for local_i in range(fcnt):
            global_fan_num = min(11, offset + local_i + 1)
            ent = self._get_per_fan_entry(global_fan_num)
            zones.append({
                "Center": [0, 0, 0] if (self.state.get("fan_lights_off") or mode == "off_center") else list(ent["Center"]),
                "Inner": [0, 0, 0] if mode in ("off_inner", "off_inner_outer") else list(ent["Inner"]),
                "Outer": [0, 0, 0] if mode in ("off_outer", "off_inner_outer") else list(ent["Outer"]),
            })
        return zones

    def _curve_target_key(self) -> str:
        txt = self.combo.currentText() if hasattr(self, "combo") else "Rear TL LCD Fan (cf:a5:87:e5:66:e1)"
        if txt == "Pump": return "Pump"
        return txt.split("(")[-1][:-1].strip() if ("(" in txt and txt.endswith(")")) else txt

    def _get_curve_temps_and_duties(self, key: str):
        temps = list(self.state.setdefault("curve_temps", {}).get(key, list(TEMP_POINTS)))
        duties = list(self.state["curves"].get(key, self.state["curves"].get("Fans", [28, 38, 52, 72, 100])))
        return temps, duties

    def _refresh_curve_targets(self):
        if not hasattr(self, "combo"): return
        cur = self.combo.currentText()
        items = []
        labels = {"2e:70:75:e5:66:e1": "Fan Rack A", "2f:56:71:e5:66:e1": "Fan Rack B", "cf:a5:87:e5:66:e1": "Rear TL LCD Fan"}
        for mac_s, d in sorted(self.engine.devices.items()):
            if not d.get("is_aio"):
                items.append(f"{labels.get(mac_s, 'Wireless Fan Group')} ({mac_s})")
        items.append("Pump")
        if [self.combo.itemText(i) for i in range(self.combo.count())] != items:
            self.combo.blockSignals(True); self.combo.clear(); self.combo.addItems(items)
            idx = self.combo.findText(cur); self.combo.setCurrentIndex(idx if idx >= 0 else 0); self.combo.blockSignals(False)

    def _fan_rpm_bounds(self, key: str):
        cal = self.state.get("fan_calibration", {})
        if key == "Pump": return (1600, 3180)
        if key in cal: return (int(cal[key].get("min", 380)), int(cal[key].get("max", 2100)))
        return (400, 1900) if key == "cf:a5:87:e5:66:e1" else (380, 2100)

    def _duty_to_rpm_for_key(self, key: str, duty: int) -> int:
        lo, hi = self._fan_rpm_bounds(key)
        return int(round(lo + ((duty - 15) / 85.0) * max(200, hi - lo)))

    def _rebuild_curve_sliders(self):
        while self.sliders_box.count():
            it = self.sliders_box.takeAt(0)
            if it.layout():
                while it.layout().count():
                    w = it.layout().takeAt(0).widget()
                    if w: w.deleteLater()
        self.sliders, self.plbls, self.tlbls = list(), list(), list()
        key = self._curve_target_key()
        temps, duties = self._get_curve_temps_and_duties(key)
        for i, (tmp, dv) in enumerate(zip(temps, duties)):
            r = QHBoxLayout()
            tl = QLabel(f"{int(round(tmp))} °C"); tl.setFixedWidth(48); tl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
            sl = QSlider(Qt.Orientation.Horizontal); sl.setRange(15, 100); sl.setValue(int(dv))
            pl = QLabel(f"{int(dv)}% (~{self._duty_to_rpm_for_key(key, int(dv))} RPM)"); pl.setFixedWidth(135); pl.setStyleSheet("font-size:12px;background:transparent")
            sl.valueChanged.connect(lambda v, idx=i: self.on_slider(idx, v))
            r.addWidget(tl); r.addWidget(sl); r.addWidget(pl); self.sliders_box.addLayout(r)
            self.tlbls.append(tl); self.sliders.append(sl); self.plbls.append(pl)

    def _save_strip_state(self):
        save_state(self.state)
    def _build_curves_page(self) -> QWidget:
        pg = QWidget(); lay = QVBoxLayout(pg); lay.setContentsMargins(0, 0, 0, 0)
        rb_box = QGroupBox(""); rb_box.setStyleSheet("QGroupBox{padding-top:8px;margin-top:0px}"); rbl = QVBoxLayout(rb_box)

        g_bar = QHBoxLayout(); g_bar.setSpacing(8); g_bar.setContentsMargins(0, 0, 0, 2)
        title_lbl = QLabel("CPU Temp / RPM Graph Curve")
        title_lbl.setStyleSheet("color:#38bdf8;font-size:13px;font-weight:bold;background:transparent")
        rem_btn = QPushButton("− Dot"); rem_btn.setFixedHeight(24)
        rem_btn.setStyleSheet("QPushButton{background:#92400e;color:#fff;font-weight:900;font-size:15px;padding:0px 13px;border-radius:4px}QPushButton:hover{background:#78350f}")
        rem_btn.clicked.connect(self.remove_curve_point)
        add_btn = QPushButton("+ Dot"); add_btn.setFixedHeight(24)
        add_btn.setStyleSheet("QPushButton{background:#16a34a;color:#fff;font-weight:900;font-size:15px;padding:0px 13px;border-radius:4px}QPushButton:hover{background:#15803d}")
        add_btn.clicked.connect(lambda: self.add_curve_point())
        self.cal_fan_btn = QPushButton("Calibrate Fan"); self.cal_fan_btn.setFixedHeight(24)
        self.cal_fan_btn.setStyleSheet("QPushButton{background:#d97706;color:#fff;font-weight:bold;font-size:11px;padding:2px 16px;border-radius:4px}QPushButton:hover{background:#b45309}")
        self.cal_fan_btn.clicked.connect(self.calibrate_selected_fan)
        self.id_fan_btn = QPushButton("Identify Fan"); self.id_fan_btn.setFixedHeight(24)
        self.id_fan_btn.setStyleSheet("QPushButton{background:#0284c7;color:#fff;font-weight:bold;font-size:11px;padding:2px 14px;border-radius:4px}QPushButton:hover{background:#0369a1}")
        self.id_fan_btn.clicked.connect(self.identify_selected_fan)
        g_bar.addWidget(title_lbl)
        g_bar.addStretch(1); g_bar.addWidget(self.id_fan_btn); g_bar.addWidget(rem_btn); g_bar.addWidget(add_btn); g_bar.addWidget(self.cal_fan_btn)
        rbl.addLayout(g_bar)

        tb = QHBoxLayout(); self.combo = QComboBox(); self.combo.addItems(("Rear TL LCD Fan (cf:a5:87:e5:66:e1)", "Pump"))
        self.combo.setFixedWidth(258); self.combo.currentTextChanged.connect(self.on_curve_changed); tb.addWidget(self.combo); tb.addStretch(1)
        for p_name, p_vals in (("Quiet", [20, 28, 40, 58, 85]), ("Balanced", [28, 38, 52, 72, 100]), ("Performance", [40, 52, 68, 85, 100]), ("Full 100%", [100, 100, 100, 100, 100])):
            pb = QPushButton(p_name); pb.setStyleSheet("background:#1e293b;color:#38bdf8;font-size:11px;padding:4px 7px")
            pb.clicked.connect(lambda _=False, vals=p_vals, nm=p_name: self.apply_curve_preset(vals, nm)); tb.addWidget(pb)
        rbl.addLayout(tb)

        self.curve_graph = CurveGraphWidget()
        self.curve_graph.pointDragged.connect(self.on_graph_point_dragged)
        self.curve_graph.pointAdded.connect(self.add_curve_point)
        rbl.addWidget(self.curve_graph)
        self.sliders_box = QVBoxLayout(); rbl.addLayout(self.sliders_box); self._rebuild_curve_sliders()

        btn_row = QHBoxLayout()
        self.save_curve_btn = QPushButton("Save && Apply Speed Curve"); self.save_curve_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_curve_btn.setStyleSheet("QPushButton{background:#0284c7;color:#fff;font-weight:bold;margin-top:6px;padding:7px;border-radius:5px}QPushButton:hover{background:#0369a1}QPushButton:pressed{background:#16a34a}")
        self.save_curve_btn.clicked.connect(self.save_curve)
        rst = QPushButton("Reset to Default"); rst.setStyleSheet("background:#334155;color:#cbd5e1;margin-top:6px;padding:7px;border-radius:5px"); rst.clicked.connect(self.reset_selected_curve)
        btn_row.addWidget(self.save_curve_btn, 2); btn_row.addWidget(rst, 1); rbl.addLayout(btn_row)

        blade_row = QHBoxLayout()
        blade_row.setSpacing(10)
        blade_lbl = QLabel("RPM Boost (+5%):")
        blade_lbl.setToolTip("Adds a +5% PWM duty boost (~+100 RPM) to selected racks—works on both standard and reverse-blade fans")
        blade_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#cbd5e1;background:transparent;margin-top:4px")
        blade_row.addWidget(blade_lbl)
        blade_map = self.state.setdefault("reverse_blades", {})
        self.rev_blade_chks = []
        blade_labels = ("Rack 1", "Rack 2", "Rack 3", "TL 1", "TL 2")
        for b_i, b_lbl in enumerate(blade_labels):
            chk = QCheckBox(b_lbl)
            chk.setChecked(bool(blade_map.get(str(b_i), False)))
            chk.setStyleSheet("color:#38bdf8;font-weight:bold;font-size:12px;background:transparent;margin-top:4px")
            def _on_blade_rev(checked: bool, idx=b_i, nm=b_lbl):
                self.state.setdefault("reverse_blades", {})[str(idx)] = bool(checked)
                save_state(self.state)
                threading.Thread(target=self.push_curves_now, daemon=True).start()
                self.show_status(f"{nm} RPM Boost (+5%): {'ON' if checked else 'OFF'}")
            chk.toggled.connect(_on_blade_rev)
            blade_row.addWidget(chk)
            self.rev_blade_chks.append(chk)
        blade_row.addStretch(1)
        rbl.addLayout(blade_row)

        lay.addWidget(rb_box); lay.addStretch()
        t0, d0 = self._get_curve_temps_and_duties(self._curve_target_key())
        lo0, hi0 = self._fan_rpm_bounds(self._curve_target_key())
        self.curve_graph.set_data(t0, d0, is_pump=(self._curve_target_key() == "Pump"), min_rpm=lo0, max_rpm=hi0)
        return pg

    def _fan_lcd_cfg(self, fan_idx: int) -> dict:
        if fan_idx == 0:
            return {
                "mode": self.state.get("tl_lcd_mode", "telemetry"),
                "image": self.state.get("tl_lcd_image", ""),
                "brightness": int(self.state.get("tl_lcd_brightness", 80)),
                "rotation": int(self.state.get("tl_lcd_rotation", 0)),
                "split_rings": bool(self.state.get("tl_lcd_split_rings", True)),
                "arc_mode": self.state.get("tl_lcd_arc_mode", "CPU / GPU"),
                "fonts": self.state.setdefault("tl_lcd_fonts", {"CPU Label": 22, "CPU Temp": 68, "GPU Label": 22, "GPU Temp": 68, "Pump RPM": 30, "Clock": 24}),
                "positions": self.state.setdefault("tl_lcd_positions", copy.deepcopy(DEFAULT_STATE["tl_lcd_positions"])),
                "colors": self.state.setdefault("tl_lcd_colors", copy.deepcopy(DEFAULT_STATE["tl_lcd_colors"])),
                "extra_items": list(self.state.get("tl_lcd_extra_items", [])),
            }
        all_ex = self.state.setdefault("extra_tl_lcds", {})
        cfg = all_ex.setdefault(str(fan_idx + 1), {})
        cfg.setdefault("mode", "idle")
        cfg.setdefault("image", "")
        cfg.setdefault("brightness", 80)
        cfg.setdefault("rotation", 0)
        cfg.setdefault("split_rings", True)
        cfg.setdefault("arc_mode", "CPU / GPU")
        cfg.setdefault("fonts", {"CPU Label": 22, "CPU Temp": 68, "GPU Label": 22, "GPU Temp": 68, "Pump RPM": 30, "Clock": 24})
        cfg.setdefault("positions", copy.deepcopy(DEFAULT_STATE["tl_lcd_positions"]))
        cfg.setdefault("colors", copy.deepcopy(DEFAULT_STATE["tl_lcd_colors"]))
        return cfg

    def _save_fan_lcd_cfg(self, fan_idx: int, cfg: dict):
        if fan_idx == 0:
            self.state["tl_lcd_mode"] = cfg["mode"]
            self.state["tl_lcd_image"] = cfg["image"]
            self.state["tl_lcd_brightness"] = cfg["brightness"]
            self.state["tl_lcd_rotation"] = cfg["rotation"]
            self.state["tl_lcd_split_rings"] = cfg["split_rings"]
            self.state["tl_lcd_arc_mode"] = cfg["arc_mode"]
            self.state["tl_lcd_fonts"] = cfg["fonts"]
            self.state["tl_lcd_positions"] = cfg["positions"]
            self.state["tl_lcd_colors"] = cfg["colors"]
            self.state["tl_lcd_extra_items"] = list(cfg.get("extra_items", []))
        else:
            self.state.setdefault("extra_tl_lcds", {})[str(fan_idx + 1)] = cfg
        save_state(self.state)

    def _all_lcd_engines(self):
        return [self.tl_lcd] + list(self.extra_lcds)

    def _build_tl_lcd_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(0, 0, 0, 0)
        lcd_box = QGroupBox("TL LCD Fan Studio (400x400 • 1cbe:0006)")
        lcd_v = QVBoxLayout(lcd_box)

        r0 = QHBoxLayout()
        flbl = QLabel("Active Fan"); flbl.setFixedWidth(70); flbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.active_lcd_cb = QComboBox()
        self.active_lcd_cb.addItems([f"Fan {i} (Rear)" if i == 1 else f"Fan {i}" for i in range(1, 9)])
        self.active_lcd_cb.currentIndexChanged.connect(self.on_active_lcd_changed)

        self.clone_all_btn = QPushButton("Clone Fan 1 -> Selected Fan")
        self.clone_all_btn.setStyleSheet("background:#334155;color:#38bdf8;font-size:11px")
        self.clone_all_btn.clicked.connect(self.clone_fan1_to_selected)
        r0.addWidget(flbl); r0.addWidget(self.active_lcd_cb); r0.addStretch(); r0.addWidget(self.clone_all_btn)
        lcd_v.addLayout(r0)

        tl_prev_row = QHBoxLayout()
        self.tl_preview_lbl = QLabel("400x400 Live Preview")
        self.tl_preview_lbl.setFixedSize(210, 210)
        self.tl_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tl_preview_lbl.setStyleSheet("background:#090d16;border:3px solid #334155;border-radius:105px;color:#64748b;font-size:11px")
        tl_prev_row.addStretch()
        tl_prev_row.addWidget(self.tl_preview_lbl)
        tl_prev_row.addStretch()
        lcd_v.addLayout(tl_prev_row)

        r1 = QHBoxLayout()
        self.lcd_mode_cb = QComboBox()
        self.lcd_mode_cb.addItems(("Live CPU + GPU Gauge", "Custom Image", "Pass-Through (Untouched)"))
        m_map = {"telemetry": 0, "image": 1, "idle": 2}
        self.lcd_mode_cb.setCurrentIndex(m_map.get(self.state.get("tl_lcd_mode", "telemetry"), 0))
        self.lcd_mode_cb.currentIndexChanged.connect(self.on_lcd_mode_changed)
        self.lcd_rot_cb = QComboBox()
        self.lcd_rot_cb.addItems(("0°", "90°", "180°", "270°"))
        self.lcd_rot_cb.setCurrentIndex((int(self.state.get("tl_lcd_rotation", 0)) // 90) % 4)
        self.lcd_rot_cb.currentIndexChanged.connect(self.on_lcd_rot_changed)
        self.lcd_img_btn = QPushButton("Upload Image...")
        self.lcd_img_btn.setStyleSheet("background:#0284c7;color:#fff")
        self.lcd_img_btn.clicked.connect(self.pick_lcd_image)
        r1.addWidget(self.lcd_mode_cb)
        r1.addWidget(self.lcd_rot_cb)
        r1.addWidget(self.lcd_img_btn)
        lcd_v.addLayout(r1)
        r2 = QHBoxLayout()
        bl = QLabel("Brightness"); bl.setFixedWidth(70); bl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.lcd_br_sl = QSlider(Qt.Orientation.Horizontal)
        self.lcd_br_sl.setRange(0, 100); self.lcd_br_sl.setFixedWidth(280)
        cur_br = int(self.state.get("tl_lcd_brightness", 80))
        self.lcd_br_sl.setValue(cur_br)
        self.lcd_br_lbl = QLabel(f"{cur_br}%"); self.lcd_br_lbl.setFixedWidth(40); self.lcd_br_lbl.setStyleSheet("font-size:12px;background:transparent")
        self.lcd_br_sl.valueChanged.connect(self.on_lcd_brightness)
        r2.addWidget(bl); r2.addWidget(self.lcd_br_sl); r2.addWidget(self.lcd_br_lbl); r2.addStretch(1)
        lcd_v.addLayout(r2)

        r_rings = QHBoxLayout()
        self.ring_style_cb = QComboBox()
        self.ring_style_cb.addItems(("Split Half-Rings", "Single Solid Ring", "Minimal Ticks", "Tachometer Needle", "Speedometer Needle", "Analog Clock (Obsidian)", "Analog Clock (Chrono)", "Analog Clock (Skeleton)"))
        tl_rs = self.state.get("tl_lcd_ring_style", "dual_arcs" if self.state.get("tl_lcd_split_rings", True) else "solid_ring")
        self.ring_style_cb.setCurrentIndex({"dual_arcs": 0, "solid_ring": 1, "minimal_ticks": 2, "tach_needle": 3, "speedo_needle": 4, "analog_clock_dark": 5, "analog_clock_chrono": 6, "analog_clock_skeleton": 7}.get(tl_rs, 0))
        self.ring_style_cb.currentIndexChanged.connect(self.on_ring_style_changed)

        self.arc_mode_cb = QComboBox()
        is_sp_init = bool(self.state.get("tl_lcd_split_rings", True))
        sp_opts = ("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU")
        sg_opts = ("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)")
        self.arc_mode_cb.addItems(sp_opts if is_sp_init else sg_opts)
        cur_am = self.state.get("tl_lcd_arc_mode", "CPU / GPU" if is_sp_init else "CPU Temp")
        if cur_am in (sp_opts if is_sp_init else sg_opts):
            self.arc_mode_cb.setCurrentText(cur_am)
        self.arc_mode_cb.currentTextChanged.connect(self.on_arc_mode_changed)

        r_rings.addWidget(self.ring_style_cb)
        r_rings.addWidget(self.arc_mode_cb)
        lcd_v.addLayout(r_rings)

        r_ring_cols = QHBoxLayout()
        cols_init = self.state.setdefault("tl_lcd_colors", copy.deepcopy(DEFAULT_STATE["tl_lcd_colors"]))

        rc0, gc0, bc0 = cols_init.get("Solid Ring", list((0, 180, 255)))
        hx0 = f"#{rc0:02x}{gc0:02x}{bc0:02x}".upper()
        self.solid_ring_btn = QPushButton(f"Solid {hx0}")
        self.solid_ring_btn.setStyleSheet(f"background:{hx0};color:{'#000' if (rc0+gc0+bc0)>380 else '#fff'}")
        self.solid_ring_btn.clicked.connect(lambda: self.pick_ring_color("Solid Ring", self.solid_ring_btn, "Solid"))

        rc1, gc1, bc1 = cols_init.get("Left Arc", list((0, 180, 255)))
        hx1 = f"#{rc1:02x}{gc1:02x}{bc1:02x}".upper()
        self.cpu_ring_btn = QPushButton(f"Left {hx1}")
        self.cpu_ring_btn.setStyleSheet(f"background:{hx1};color:{'#000' if (rc1+gc1+bc1)>380 else '#fff'}")
        self.cpu_ring_btn.clicked.connect(lambda: self.pick_ring_color("Left Arc", self.cpu_ring_btn, "Left"))

        rc2, gc2, bc2 = cols_init.get("Right Arc", list((168, 85, 247)))
        hx2 = f"#{rc2:02x}{gc2:02x}{bc2:02x}".upper()
        self.gpu_ring_btn = QPushButton(f"Right {hx2}")
        self.gpu_ring_btn.setStyleSheet(f"background:{hx2};color:{'#000' if (rc2+gc2+bc2)>380 else '#fff'}")
        self.gpu_ring_btn.clicked.connect(lambda: self.pick_ring_color("Right Arc", self.gpu_ring_btn, "Right"))

        r_ring_cols.addWidget(self.solid_ring_btn)
        r_ring_cols.addWidget(self.cpu_ring_btn)
        r_ring_cols.addWidget(self.gpu_ring_btn)
        lcd_v.addLayout(r_ring_cols)

        r_tl_tk = QHBoxLayout()
        self.tl_tk_l_min = QPushButton("-"); self.tl_tk_l_min.setFixedSize(30, 28); self.tl_tk_l_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tl_tk_l_min.clicked.connect(lambda: self.step_tl_tick_dim("tl_lcd_tick_len", -2, 4, 48))
        self.tl_tk_lbl = QLabel(f"H:{int(self.state.get('tl_lcd_tick_len', 16))}"); self.tl_tk_lbl.setFixedSize(42, 26); self.tl_tk_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.tl_tk_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8")
        self.tl_tk_l_pls = QPushButton("+"); self.tl_tk_l_pls.setFixedSize(30, 28); self.tl_tk_l_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tl_tk_l_pls.clicked.connect(lambda: self.step_tl_tick_dim("tl_lcd_tick_len", 2, 4, 48))
        self.tl_tk_h_box = QFrame(); self.tl_tk_h_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _tl_hl = QHBoxLayout(self.tl_tk_h_box); _tl_hl.setContentsMargins(2, 1, 2, 1); _tl_hl.setSpacing(2)
        for _w in (self.tl_tk_l_min, self.tl_tk_lbl, self.tl_tk_l_pls): _tl_hl.addWidget(_w)

        self.tl_tk_w_min = QPushButton("-"); self.tl_tk_w_min.setFixedSize(30, 28); self.tl_tk_w_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tl_tk_w_min.clicked.connect(lambda: self.step_tl_tick_dim("tl_lcd_tick_width", -1, 1, 16))
        self.tl_tk_w_lbl = QLabel(f"W:{int(self.state.get('tl_lcd_tick_width', 4))}"); self.tl_tk_w_lbl.setFixedSize(40, 26); self.tl_tk_w_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.tl_tk_w_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8")
        self.tl_tk_w_pls = QPushButton("+"); self.tl_tk_w_pls.setFixedSize(30, 28); self.tl_tk_w_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.tl_tk_w_pls.clicked.connect(lambda: self.step_tl_tick_dim("tl_lcd_tick_width", 1, 1, 16))
        self.tl_tk_w_box = QFrame(); self.tl_tk_w_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _tl_wl = QHBoxLayout(self.tl_tk_w_box); _tl_wl.setContentsMargins(2, 1, 2, 1); _tl_wl.setSpacing(2)
        for _w in (self.tl_tk_w_min, self.tl_tk_w_lbl, self.tl_tk_w_pls): _tl_wl.addWidget(_w)

        trc2, tgc2, tbc2 = cols_init.get("Tick Color", [125, 211, 252])
        thx2 = f"#{trc2:02x}{tgc2:02x}{tbc2:02x}".upper()
        self.tl_tk_col_btn = QPushButton(f"Tick {thx2}")
        self.tl_tk_col_btn.setFixedWidth(138)
        self.tl_tk_col_btn.setStyleSheet(f"background:{thx2};color:{'#000' if (trc2+tgc2+tbc2)>380 else '#fff'};font-weight:bold")
        self.tl_tk_col_btn.clicked.connect(lambda: self.pick_ring_color("Tick Color", self.tl_tk_col_btn, "Tick"))
        r_tl_tk.addWidget(self.tl_tk_h_box); r_tl_tk.addSpacing(6); r_tl_tk.addWidget(self.tl_tk_w_box); r_tl_tk.addSpacing(6); r_tl_tk.addWidget(self.tl_tk_col_btn); r_tl_tk.addStretch(1)
        lcd_v.addLayout(r_tl_tk)
        r3 = QHBoxLayout()
        self.lcd_font_target = QComboBox()
        self.lcd_font_target.setFixedWidth(118); self.lcd_font_target.addItems(["CPU Label", "CPU Temp", "CPU Load %", "GPU Label", "GPU Temp", "GPU Edge", "GPU Junc", "GPU Load %", "Pump RPM", "Clock", "Coolant", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"])
        self.lcd_font_target.currentTextChanged.connect(self.on_lcd_font_target_changed)

        fonts_map = self.state.setdefault("tl_lcd_fonts", {"CPU Label": 22, "CPU Temp": 68, "GPU Label": 22, "GPU Temp": 68, "Pump RPM": 30, "Clock": 24})
        cur_pt = int(fonts_map.get("CPU Temp", 68))

        self.pt_minus_btn = QPushButton("−")
        self.pt_minus_btn.setFixedSize(36, 32)
        self.pt_minus_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px")
        self.pt_minus_btn.clicked.connect(lambda: self.step_lcd_font(-2))

        self.pt_val_lbl = QLabel(f"{cur_pt} pt")
        self.pt_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pt_val_lbl.setFixedWidth(54)
        self.pt_val_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#38bdf8;background:transparent")

        self.pt_plus_btn = QPushButton("+")
        self.pt_plus_btn.setFixedSize(36, 32)
        self.pt_plus_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px")
        self.pt_plus_btn.clicked.connect(lambda: self.step_lcd_font(2))

        ra, ga, ba = cols_init.get("CPU Label", list((148, 163, 184)))
        hxa = f"#{ra:02x}{ga:02x}{ba:02x}".upper()
        self.lcd_acc_btn = QPushButton(f"Color {hxa}")
        self.lcd_acc_btn.setStyleSheet(f"background:{hxa};color:{'#000' if (ra+ga+ba)>380 else '#fff'}")
        self.lcd_acc_btn.clicked.connect(self.pick_lcd_accent)

        self.tl_extra_top_cb = QComboBox(); self.tl_extra_top_cb.setFixedWidth(124); self.tl_extra_top_cb.addItems(["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "CPU Watts", "GPU Watts", "Swap Used"])
        tl_saved_ex = self._fan_lcd_cfg(0).get("extra_items", [])
        if tl_saved_ex and tl_saved_ex[0] in ["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "CPU Watts", "GPU Watts", "Swap Used"]: self.tl_extra_top_cb.setCurrentText(tl_saved_ex[0])
        self.tl_extra_top_cb.currentTextChanged.connect(self.on_tl_extra_target_changed)
        def _tl_vbar(hex_col: str):
            f = QFrame(); f.setFixedSize(4, 26); f.setStyleSheet(f"background:{hex_col};border-radius:2px;border:none"); return f
        r3.addWidget(_tl_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.lcd_font_target); r3.addSpacing(12); r3.addWidget(_tl_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.tl_extra_top_cb); r3.addSpacing(10); r3.addWidget(_tl_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.pt_minus_btn)
        r3.addWidget(self.pt_val_lbl)
        r3.addWidget(self.pt_plus_btn); r3.addSpacing(6); r3.addWidget(_tl_vbar("#38bdf8"))
        r3.addStretch()
        r3.addWidget(self.lcd_acc_btn)
        lcd_v.addLayout(r3)

        r4 = QHBoxLayout()
        self.lcd_pos_target = QComboBox()
        self.lcd_pos_target.setFixedWidth(118); self.lcd_pos_target.addItems(["CPU Label", "CPU Temp", "CPU Load %", "GPU Label", "GPU Temp", "GPU Edge", "GPU Junc", "GPU Load %", "Pump RPM", "Clock", "Coolant", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"])
        self.lcd_pos_target.currentTextChanged.connect(self.on_lcd_pos_target_changed)

        self.pos_left_btn = QPushButton("◀")
        self.pos_left_btn.setFixedSize(34, 32)
        self.pos_left_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:15px;padding:0px")
        self.pos_left_btn.clicked.connect(lambda: self.nudge_lcd_pos(-4, 0))

        self.pos_right_btn = QPushButton("▶")
        self.pos_right_btn.setFixedSize(34, 32)
        self.pos_right_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:15px;padding:0px")
        self.pos_right_btn.clicked.connect(lambda: self.nudge_lcd_pos(4, 0))

        self.pos_up_btn = QPushButton("▲")
        self.pos_up_btn.setFixedSize(34, 32)
        self.pos_up_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:15px;padding:0px")
        self.pos_up_btn.clicked.connect(lambda: self.nudge_lcd_pos(0, -4))

        self.pos_down_btn = QPushButton("▼")
        self.pos_down_btn.setFixedSize(34, 32)
        self.pos_down_btn.setStyleSheet("background:#334155;color:#f8fafc;font-size:15px;padding:0px")
        self.pos_down_btn.clicked.connect(lambda: self.nudge_lcd_pos(0, 4))

        self.pos_xy_lbl = QLabel("126, 96")
        self.pos_xy_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pos_xy_lbl.setFixedWidth(56)
        self.pos_xy_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:transparent")

        rst_btn = QPushButton("Reset")
        rst_btn.setStyleSheet("background:#1e293b;color:#94a3b8;font-size:11px;border:1px solid #334155;padding:5px 8px")
        rst_btn.clicked.connect(self.reset_lcd_positions)

        self.tl_extra_bot_cb = QComboBox(); self.tl_extra_bot_cb.setFixedWidth(124); self.tl_extra_bot_cb.addItems(["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "CPU Watts", "GPU Watts", "Swap Used"])
        if len(tl_saved_ex) > 1 and tl_saved_ex[1] in ["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "CPU Watts", "GPU Watts", "Swap Used"]: self.tl_extra_bot_cb.setCurrentText(tl_saved_ex[1])
        self.tl_extra_bot_cb.currentTextChanged.connect(self.on_tl_extra_target_changed)
        self.lcd_font_target.setEnabled(self.tl_extra_top_cb.currentText() == "None (Off)")
        self.lcd_pos_target.setEnabled(self.tl_extra_bot_cb.currentText() == "None (Off)")
        r4.addWidget(_tl_vbar("#ef4444")); r4.addSpacing(5); r4.addWidget(self.lcd_pos_target); r4.addSpacing(12); r4.addWidget(_tl_vbar("#ef4444")); r4.addSpacing(5); r4.addWidget(self.tl_extra_bot_cb); r4.addSpacing(10); r4.addWidget(_tl_vbar("#ef4444")); r4.addSpacing(5); r4.addWidget(self.pos_left_btn)
        r4.addWidget(self.pos_right_btn)
        r4.addWidget(self.pos_up_btn)
        r4.addWidget(self.pos_down_btn); r4.addSpacing(6); r4.addWidget(_tl_vbar("#ef4444"))
        r4.addWidget(self.pos_xy_lbl)
        r4.addStretch()
        r4.addWidget(rst_btn)
        lcd_v.addLayout(r4)

        r_pre_tl = QHBoxLayout()
        pl_tl = QLabel("Gauge Preset"); pl_tl.setFixedWidth(82); pl_tl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.tl_preset_cb = QComboBox()
        self.tl_preset_cb.addItems(list(self._get_gauge_presets().keys()))
        b_apply_tl = QPushButton("Load"); b_apply_tl.setStyleSheet("background:#0284c7;color:#fff;padding:5px 10px")
        b_apply_tl.clicked.connect(self.apply_tl_preset)
        b_save_tl = QPushButton("Save As..."); b_save_tl.setStyleSheet("background:#334155;color:#38bdf8;padding:5px 10px")
        b_save_tl.clicked.connect(lambda: self.save_new_preset("tl"))
        b_del_tl = QPushButton("Del"); b_del_tl.setStyleSheet("background:#1e293b;color:#f87171;padding:5px 8px")
        b_del_tl.clicked.connect(lambda: self.delete_preset(self.tl_preset_cb))
        r_pre_tl.addWidget(pl_tl); r_pre_tl.addWidget(self.tl_preset_cb, 1); r_pre_tl.addWidget(b_apply_tl); r_pre_tl.addWidget(b_save_tl); r_pre_tl.addWidget(b_del_tl)
        lcd_v.addLayout(r_pre_tl)
        lcd_v.addSpacing(16)
        tl_prev_bot_row = QHBoxLayout()
        self.tl_preview_lbl_bot = QLabel("400x400 Live Preview")
        self.tl_preview_lbl_bot.setFixedSize(210, 210)
        self.tl_preview_lbl_bot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tl_preview_lbl_bot.setStyleSheet("background:#090d16;border:3px solid #334155;border-radius:105px;color:#64748b;font-size:11px")
        tl_prev_bot_row.addStretch()
        tl_prev_bot_row.addWidget(self.tl_preview_lbl_bot)
        tl_prev_bot_row.addStretch()
        lcd_v.addLayout(tl_prev_bot_row)

        lay.addWidget(lcd_box)

        self.extra_toggle_btn = QPushButton("▸ Multi-Fan Quick Actions (Fan 2 – Fan 8)")
        self.extra_toggle_btn.setCheckable(True)
        self.extra_toggle_btn.setStyleSheet("text-align:left;background:#1e293b;color:#38bdf8;border:1px solid #334155;margin-top:6px")
        self.extra_toggle_btn.toggled.connect(self.on_toggle_extra_lcds)
        lay.addWidget(self.extra_toggle_btn)

        self.extra_box = QGroupBox("Batch Control for Additional TL LCD Fans (Fan 2 – Fan 8)")
        self.extra_box.setVisible(False)
        ev = QHBoxLayout(self.extra_box)
        b_clone_all = QPushButton("Apply Fan 1 Style to All (2–8)")
        b_clone_all.setStyleSheet("background:#0284c7;color:#fff")
        b_clone_all.clicked.connect(self.clone_fan1_to_all)
        b_idle_all = QPushButton("Set Fans 2–8 to Pass-Through")
        b_idle_all.setStyleSheet("background:#334155;color:#cbd5e1")
        b_idle_all.clicked.connect(self.set_extra_fans_idle)
        ev.addWidget(b_clone_all)
        ev.addWidget(b_idle_all)
        lay.addWidget(self.extra_box)
        lay.addStretch()
        return pg

    def _build_manual_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        sections = (
            (
                "⚠️ Work in Progress (Beta) — Project Status & Compatibility",
                "#f59e0b",
                "• <b>Active Development:</b> This software is a work in progress. Features are built and tested on live Lian Li hardware, so certain options, wireless RF timings, or USB reset paths may vary or remain incomplete across different motherboards, USB hubs, and device firmware versions.<br>"
                "• <b>Feedback & Testing:</b> Use the controls below with your specific hardware setup in mind, and always verify fan/pump RPM behavior after changing curves."
            ),
            (
                "1. Motherboard Sensor Driver (Nuvoton NCT6687D)",
                "#c084fc",
                "• <b>Why It Matters:</b> Many newer AMD AM5 (B650/X670/X870) and Intel (Z690/Z790/Z890) motherboards use the <b>Nuvoton NCT6687-R</b> Super-I/O sensor chip, which requires the out-of-tree <code>nct6687d</code> kernel module so Linux exposes motherboard fan headers and <code>CPU Vcore</code>.<br>"
                "• <b>Arch / Garuda / CachyOS Install:</b> Run <code>paru -S nct6687d-dkms</code> (or <code>yay -S nct6687d-dkms</code>), load it immediately with <code>sudo modprobe nct6687</code>, and persist it across reboots with <code>echo nct6687 | sudo tee /etc/modules-load.d/nct6687.conf</code>.<br>"
                "• <b>Ubuntu / Debian / Fedora Install:</b> Build via DKMS from the <code>Fred78290/nct6687d</code> repository on GitHub (<code>sudo make dkms/install &amp;&amp; sudo modprobe nct6687</code>).<br>"
                "• <b>What It Unlocks:</b> Enables live <b>Motherboard Pump Header</b>, <b>CPU Fan Header</b>, and <b>System Fan #1–#6</b> RPM readouts in <b>System Monitor</b>, plus live <b>CPU Vcore</b> for AMD Ryzen package wattage."
            ),
            (
                "2. Desktop Mode (480×480 Live Desktop Mirror)",
                "#a855f7",
                "• Click the purple <b>Desktop Mode</b> button (under Bind Lock in the HydroShift II 480 LCD tab) to stream your live Linux desktop onto the 480×480 pump display.<br>"
                "• On Wayland (GNOME), a native <b>Share Screen</b> dialog opens once so you can choose your monitor or an individual window. When active, the button turns bright purple with a green rim (<b>Desktop Mode: ON ●</b>).<br>"
                "• Use the <b>Desktop Region</b> bar below the mode dropdown to switch between <b>Full Screen Fit</b> (default), <b>Center of Screen</b>, or <b>Follow Mouse Cursor</b>, and select crop zoom sizes from <b>480×480 (1:1)</b> up to <b>1200×1200</b>.<br>"
                "• Click <b>Desktop Mode: ON ●</b> again anytime to stop mirroring and return immediately to your live CPU + GPU telemetry gauge."
            ),
            (
                "3. Reset 480 MCU & Reset MCU 400",
                "#f59e0b",
                "• Clicking <b>Reset 480 MCU</b> closes active USB LCD handles, blanks, de-authorizes, and re-enumerates USB device <b>8-10 (1cbe:a034)</b> for 2.5 seconds (leaving your TL LCD completely untouched) via <code>pkexec</code>, and re-initializes the 480×480 display.<br>"
                "• It is 100% safe—it acts just like unplugging and replugging the internal USB 2.0 header cable without touching firmware or flash memory.<br>"
                "• Use <b>Reset 480 MCU</b> if the 480×480 screen ever freezes after sleep/wake.<br>• Use <b>Reset MCU 400</b> (directly below Reset 480 MCU) to auto-detect and power-cycle your TL Rear LCD (400×400) via <code>pkexec</code> without touching your 480×480 screen.<br>• <b>Hub vs. Motherboard Header Note:</b> Both buttons automatically detect their USB port by VID:PID. Ports routed through a power-switching USB hub chip (such as <b>8-8</b>) cut 5V VBUS power and trigger a full cold hardware boot logo, whereas direct unswitched motherboard root headers (such as <b>8-10</b>) keep 5V standby power on and perform a clean screen blank + USB driver re-enumeration."
            ),
            (
                "4. Bind 480 LCD, Unbind 480 LCD & Bind Lock",
                "#38bdf8",
                "• <b>Bind 480 LCD (Green):</b> Pairs the HydroShift II wireless transceiver to your L-Wireless USB dongle (Channel 11) for wireless pump telemetry and built-in AIO themes.<br>"
                "• <b>Unbind 480 LCD (Red):</b> Releases the AIO from RF wireless override so custom USB gauges, uploaded images, and Desktop Mode run uninterrupted.<br>"
                "• <b>Bind Lock (Amber):</b> Toggles the RF binding lock broadcast (<code>0x12 0x15</code>) so bound receivers stay locked to your master dongle and cannot be hijacked or accidentally dropped.<br>"
                "• <b>Beacon Status:</b> Shows live RF beacon reception from the AIO transceiver (<i>Beacon: Active</i> when transmitting, or <i>No Beacon</i> if the wireless transceiver is offline)."
            ),
            (
                "5. CPU Temp / RPM Graph Curve & Fan Calibration",
                "#22c55e",
                "• Select any individual fan rack or the AIO pump from the dropdown, then drag any node directly on the graph or adjust the synchronized sliders below.<br>"
                "• Click <b>Identify Fan</b> (to the left of <b>− Dot</b>) to light up the currently selected fan rack or AIO pump ring in solid bright blue for 4 seconds so you can visually locate which physical rack you are tuning.<br>• Use <b>+ Dot</b> (or double-click anywhere on the graph) to add up to 8 control points, and <b>− Dot</b> to remove points (minimum 3).<br>"
                "• Click <b>Calibrate Fan</b> to spin the selected fan rack to 100% for 6 seconds and 15% for 6 seconds—automatically measuring its true hardware min/max RPM and calibrating the graph's Y-axis scale.<br>"
                "• Click <b>Save &amp; Apply Speed Curve</b> to store your curve in <code>profile.json</code> and push new speeds to the fans immediately."
            ),
            (
                "6. TL Rear LCD (400×400), RGB Zones & Boot Service",
                "#0ea5e9",
                "• <b>TL Rear LCD Studio:</b> Supports up to 8 daisy-chained TL LCD fans with independent telemetry gauges, custom images, rotation (0°–270°), and one-click cloning from Fan 1.<br>"
                "• <b>RGB Fan Lighting:</b> Controls Center blades, Inner trim, and Outer side mirrors independently, plus dedicated <b>TL Rear Ring Color &amp; Brightness</b> controls.<br>"
                "• <b>Startup &amp; Boot Service (Settings):</b> Enables <code>lianli-suite-boot.service</code> so your saved fan curves, RGB colors, and TL LCD telemetry start automatically at power-on before desktop login."
            ),
        )

        for title, accent, body_html in sections:
            box = QGroupBox(title)
            box.setStyleSheet(f"QGroupBox{{font-weight:bold;color:{accent};border:1px solid #263248;border-radius:8px;margin-top:8px;padding-top:16px}} QGroupBox::title{{subcontrol-origin:margin;left:12px;padding:0 6px}}")
            bv = QVBoxLayout(box)
            lbl = QLabel(body_html)
            lbl.setWordWrap(True)
            lbl.setTextFormat(Qt.TextFormat.RichText)
            lbl.setStyleSheet("font-size:12px;color:#cbd5e1;line-height:1.45;background:transparent")
            bv.addWidget(lbl)
            lay.addWidget(box)

        lic_lbl = QLabel("Copyright © 2026 Gary Costigan • GPL-3.0 License")
        lic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lic_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#e2e8f0;margin-top:8px;background:transparent")
        lay.addWidget(lic_lbl)
        lay.addStretch()
        return pg

    def _refresh_sysmon_weather(self):
        self._sysmon_wx_text = "🌤️ Refreshing..."
        if hasattr(self, "_sysmon_wx_lbl"): (self._sysmon_wx_lbl.setText(self._sysmon_wx_text), self.hdr_wx_lbl.setText(self._sysmon_wx_text) if hasattr(self, "hdr_wx_lbl") else None)
        def _f():
            import re
            try:
                raw = subprocess.check_output(["curl", "-s", "-m", "5", "https://wttr.in"], stderr=subprocess.DEVNULL).decode("utf-8", "ignore")
                plain = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                lines = [ln.strip() for ln in plain.splitlines() if ln.strip()]
                city = lines[0].split(":", 1)[1].split(",")[0].strip() if lines and ":" in lines[0] else "Local"
                cond = re.sub(r"^[^A-Za-z]+", "", lines[1]).strip() if len(lines) > 1 else ""
                tm = re.search(r"([+-]?\d+(?:\(\d+\))?\s*°[FC])", plain)
                temp = tm.group(1).replace(" ", "") if tm else ""
                cl = cond.lower()
                ico = "🌧️" if "rain" in cl or "shower" in cl else ("❄️" if "snow" in cl else ("⛈️" if "thunder" in cl else ("☁️" if "cloud" in cl or "overcast" in cl else ("☀️" if "sun" in cl or "clear" in cl else "🌤️"))))
                self._sysmon_wx_text = f"{ico} {temp} {cond} • {city}".strip() if temp else "🌤️ Weather offline"
            except Exception:
                self._sysmon_wx_text = "🌤️ Weather offline"
        threading.Thread(target=_f, daemon=True).start()

    def _build_sysmon_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        def _make_card(title: str, accent: str, rows: list):
            box = QGroupBox(title)
            box.setStyleSheet(f"QGroupBox{{font-size:13px;font-weight:bold;color:{accent};border:1px solid #334155;border-radius:8px;margin-top:8px;padding-top:14px}}QGroupBox::title{{subcontrol-origin:margin;left:12px;padding:0 6px}}")
            gl = QVBoxLayout(box)
            gl.setSpacing(6)
            for key, label in rows:
                r = QHBoxLayout()
                kl = QLabel(label)
                kl.setStyleSheet("font-size:12px;color:#94a3b8;background:transparent")
                vl = QLabel("--")
                vl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                vl.setStyleSheet("font-size:13px;font-weight:bold;color:#f8fafc;background:transparent")
                r.addWidget(kl)
                r.addStretch(1)
                r.addWidget(vl)
                gl.addLayout(r)
                self._sysmon_lbls[key] = vl
            return box

        self._sysmon_lbls = {}
        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        cpu_card = _make_card("Processor (CPU)", "#38bdf8", [
            ("cpu_temp", "Package Temperature"),
            ("cpu_freq", "Average Core Clock"),
            ("cpu_load", "CPU Utilization"),
            ("cpu_power", "CPU Package Power"),
        ])
        _wx_r = QHBoxLayout(); self._sysmon_wx_lbl = QLabel("🌤️ Loading weather..."); self._sysmon_wx_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#fde047;background:#0f172a;border:1px solid #334155;border-radius:6px;padding:3px 8px"); _wxr = QPushButton("↻"); _wxr.setFixedSize(24, 24); _wxr.setStyleSheet("font-size:12px;font-weight:bold;padding:0px;border:1px solid #334155;border-radius:5px;background:#0f172a;color:#94a3b8"); _wxr.clicked.connect(self._refresh_sysmon_weather); _wx_r.addWidget(self._sysmon_wx_lbl, 1); _wx_r.addWidget(_wxr); cpu_card.layout().insertLayout(0, _wx_r); top_row.addWidget(cpu_card, 1); self._refresh_sysmon_weather(); self._wx_tmr = QTimer(self); self._wx_tmr.timeout.connect(self._refresh_sysmon_weather); self._wx_tmr.start(900000); self._wx_ui_tmr = QTimer(self); self._wx_ui_tmr.timeout.connect(lambda: (self._sysmon_wx_lbl.setText(self._sysmon_wx_text), self.hdr_wx_lbl.setText(self._sysmon_wx_text)) if getattr(self, "_sysmon_wx_text", "") and self._sysmon_wx_lbl.text() != self._sysmon_wx_text else None); self._wx_ui_tmr.start(400)
        top_row.addWidget(_make_card("Graphics (GPU)", "#c084fc", [
            ("gpu_temp", "GPU Core Temperature"),
            ("gpu_edge", "GPU Edge Temperature"),
            ("gpu_junc", "GPU Junction Temperature"),
            ("vram_temp", "GPU VRAM Temperature"),
            ("gpu_freq", "GPU Core Clock"),
            ("vram_freq", "GPU VRAM Clock"),
            ("gpu_load", "GPU Utilization"),
            ("vram_used", "Dedicated VRAM Used"),
            ("gpu_power", "GPU Board Power"),
        ]), 1)
        lay.addLayout(top_row)

        bot_row = QHBoxLayout()
        bot_row.setSpacing(12)
        bot_row.addWidget(_make_card("Memory & System", "#4ade80", [
            ("ram_used", "System RAM Used"),
            ("ram_avail", "System RAM Available"),
            ("ram_freq", "Memory Speed"),
            ("ram_clk", "Memory Clock"),
            ("ram_temp", "DDR5 DIMM Temperature"),
            ("ssd1_temp", "NVMe SSD 1 Temperature"),
            ("ssd2_temp", "NVMe SSD 2 Temperature"),
            ("ssd3_temp", "NVMe SSD 3 Temperature"),
            ("ssd4_temp", "NVMe SSD 4 Temperature"),
            ("ssd_temp", "NVMe SSD Temperature"),
            ("swap_used", "Swap Used"),
            ("uptime", "System Uptime"),
        ]), 1)
        bot_row.addWidget(_make_card("Lian Li Cooling & RF Hardware", "#22d3ee", [
            ("coolant", "HydroShift II Coolant Temp"),
            ("pump_rpm", "HydroShift II Pump Speed"),
            ("mb_pump", "Motherboard Pump Header"),
            ("mb_cpu_fan", "Motherboard CPU Fan Header"),
            ("mb_sys3", "Motherboard Sys Fan #3"),
            ("mb_sys4", "Motherboard Sys Fan #4"),
            ("fan_racks", "Active Fan Rack RPMs"),
            ("rf_devs", "L-Wireless Dongle & Devices"),
        ]), 1)
        lay.addLayout(bot_row)
        lay.addStretch(1)
        return w

    @staticmethod
    def _read_hwmon_fan(target_label: str) -> str:
        for lbl_p in pathlib.Path("/sys/class/hwmon").glob("hwmon*/fan*_label"):
            try:
                if lbl_p.read_text().strip() == target_label:
                    inp_p = lbl_p.with_name(lbl_p.name.replace("_label", "_input"))
                    if inp_p.exists():
                        rpm = int(inp_p.read_text().strip())
                        return f"{rpm} RPM"
            except Exception:
                pass
        return "--"

    def _refresh_sysmon_page(self, dev_cnt: int):
        if not getattr(self, "_sysmon_lbls", None):
            return
        ex = _get_extra_telemetry()
        cpu_t = float(getattr(self, "last_cpu", 0.0) or 0.0)
        gpu_t = float(getattr(self, "last_gpu", 0.0) or 0.0)
        pump_r = int(getattr(self, "live_pump_rpm", 0) or 0)
        cool_c = float(getattr(self, "live_coolant_c", 0.0) or 0.0)
        rack_rpms = []
        for idx, d in enumerate([x for x in self.engine.devices.values() if not x.get("is_aio") and x.get("rx_type") != 0x02], 1):
            active = [r for r in d.get("rpms", []) if r > 0]
            if active:
                rack_rpms.append(f"R{idx}: {int(sum(active) / len(active))} RPM")
        vals = {
            "cpu_temp": f"{cpu_t:.1f} °C" if cpu_t > 0 else "--",
            "cpu_freq": ex.get("{cpu_freq}", "--"),
            "cpu_load": ex.get("{cpu_load}", "--"),
            "cpu_power": ex.get("{cpu_power}", "--"),
            "gpu_temp": f"{gpu_t:.1f} °C" if gpu_t > 0 else "--",
            "gpu_edge": ex.get("{gpu_edge}", "--").replace("°", " °C") if ex.get("{gpu_edge}", "--") != "--°" else "--",
            "gpu_junc": ex.get("{gpu_junc}", "--").replace("°", " °C") if ex.get("{gpu_junc}", "--") != "--°" else "--",
            "vram_temp": ex.get("{vram_temp}", "--").replace("°", " °C") if ex.get("{vram_temp}", "--") != "--°" else "--",
            "gpu_freq": ex.get("{gpu_freq}", "--"),
            "vram_freq": ex.get("{vram_freq}", "--"),
            "gpu_load": ex.get("{gpu_load}", "--"),
            "vram_used": ex.get("{vram_used}", "--"),
            "gpu_power": ex.get("{gpu_power}", "--"),
            "ram_used": ex.get("{ram_used}", "--"),
            "ram_avail": ex.get("{ram_avail}", "--"),
            "ram_freq": (rf_s := ex.get("{ram_freq}", "--")),
            "ram_clk": f"{int(rf_s.split()[0]) // 2} MHz" if rf_s.split()[0].isdigit() else "--",
            "ram_temp": ex.get("{ram_temp}", "--").replace("°", " °C") if ex.get("{ram_temp}", "--") != "--°" else "--",
            "ssd1_temp": ex.get("{ssd1_full}", "--"),
            "ssd2_temp": ex.get("{ssd2_full}", "--"),
            "ssd3_temp": ex.get("{ssd3_full}", "--"),
            "ssd4_temp": ex.get("{ssd4_full}", "--"),
            "ssd_temp": ex.get("{ssd_all}", "--"),
            "swap_used": ex.get("{swap_used}", "--"),
            "uptime": ex.get("{uptime}", "--"),
            "coolant": f"{cool_c:.1f} °C" if cool_c > 0 else "-- (No AIO RF)",
            "pump_rpm": f"{pump_r} RPM" if pump_r > 0 else "0 RPM",
            "mb_pump": self._read_hwmon_fan("Pump Fan"),
            "mb_cpu_fan": self._read_hwmon_fan("CPU Fan"),
            "mb_sys3": self._read_hwmon_fan("System Fan #3"),
            "mb_sys4": self._read_hwmon_fan("System Fan #4"),
            "fan_racks": "  |  ".join(rack_rpms) if rack_rpms else "No active fan RPMs",
            "rf_devs": f"{dev_cnt} device(s) online" if dev_cnt > 0 else "Scanning...",
        }
        for k, txt in vals.items():
            if k in self._sysmon_lbls:
                self._sysmon_lbls[k].setText(txt)

    def _build_theme_designer_page(self) -> QWidget:
        self.theme_designer = ThemeDesignerWidget(self)
        return self.theme_designer

    def _build_settings_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(0, 0, 0, 0)

        auto_box = QGroupBox("Startup & Background Service")
        av = QVBoxLayout(auto_box)
        av.setSpacing(10)

        desktop_file = pathlib.Path.home() / ".config/autostart/lianli-suite.desktop"
        if not desktop_file.exists() and not self.state.get("login_auto_configured"):
            self.on_toggle_login_autostart(True)
            self.state["login_auto_configured"] = True
            save_state(self.state)

        self.login_auto_chk = QCheckBox("Start GUI Automatically at Desktop Login (Recommended)")
        self.login_auto_chk.setChecked(desktop_file.exists())
        self.login_auto_chk.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self.login_auto_chk.toggled.connect(self.on_toggle_login_autostart)

        login_desc = QLabel("Creates ~/.config/autostart/lianli-suite.desktop so the full control window opens when you log in.")
        login_desc.setWordWrap(True)
        login_desc.setStyleSheet("font-size:12px;color:#94a3b8;padding-left:22px;background:transparent")

        self.start_tray_chk = QCheckBox("Start Minimized to Top System Tray (Tray Icon Only on Launch)")
        self.start_tray_chk.setChecked(bool(self.state.get("start_minimized_tray", False)))
        self.start_tray_chk.setStyleSheet("color:#eab308;font-weight:bold;background:transparent")
        def _on_start_tray(checked: bool):
            self.state["start_minimized_tray"] = bool(checked)
            save_state(self.state)
            self.show_status(f"Start Minimized to Top Tray: {'ON (tray icon only at boot/login)' if checked else 'OFF (opens full window on desktop)'}")
        self.start_tray_chk.toggled.connect(_on_start_tray)

        tray_desc = QLabel("When ON, launching at login starts silently in the top system tray only. When OFF, the full control window opens on your desktop.")
        tray_desc.setWordWrap(True)
        tray_desc.setStyleSheet("font-size:12px;color:#94a3b8;padding-left:22px;background:transparent")

        sys_unit = pathlib.Path("/etc/systemd/system/lianli-suite-boot.service")
        self.sys_auto_chk = QCheckBox("Start Headless Hardware Engine at System Boot (Recommended)")
        self.sys_auto_chk.setChecked(sys_unit.exists() or not self.state.get("sys_auto_prompted", False))
        self.sys_auto_chk.setStyleSheet("color:#38bdf8;font-weight:bold;background:transparent")
        self.sys_auto_chk.toggled.connect(self.on_toggle_system_autostart)

        sys_desc = QLabel("Installs a systemd service so fan/pump curves, RGB zones, and TL LCD telemetry run immediately at power-on.")
        sys_desc.setWordWrap(True)
        sys_desc.setStyleSheet("font-size:12px;color:#94a3b8;padding-left:22px;background:transparent")

        rec_note = QLabel("Recommended: Keep both options enabled for proper startup — the boot engine takes control immediately at power-on, and the desktop GUI takes over automatically when you log in.")
        rec_note.setWordWrap(True)
        rec_note.setStyleSheet("font-size:12px;font-weight:bold;color:#facc15;background:#0f172a;border:1px solid #334155;border-radius:6px;padding:8px;margin-top:6px")

        av.addWidget(self.start_tray_chk)
        av.addWidget(tray_desc)
        av.addWidget(self.login_auto_chk)
        av.addWidget(login_desc)
        av.addWidget(self.sys_auto_chk)
        av.addWidget(sys_desc)
        av.addWidget(rec_note)
        lay.addWidget(auto_box)

        ui_box = QGroupBox("Appearance & Window Transparency")
        uv = QVBoxLayout(ui_box)
        uv.setSpacing(10)

        def _make_color_slider_row(title_txt: str, state_key: str, default_val: int):
            row = QHBoxLayout()
            row.setSpacing(10)
            lbl = QLabel(title_txt)
            lbl.setFixedWidth(165)
            lbl.setStyleSheet("color:#e2e8f0;font-size:12px;font-weight:bold;background:transparent")
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(0, 360)
            sld.setValue(int(self.state.get(state_key, default_val)))
            swatch = QLabel()
            swatch.setFixedSize(26, 20)
            val_lbl = QLabel()
            val_lbl.setFixedWidth(64)
            val_lbl.setStyleSheet("color:#94a3b8;font-size:11px;background:transparent")
            def _on_val(v: int):
                self.state[state_key] = int(v)
                save_state(self.state)
                hx = self._slider_val_to_hex(int(v), state_key)
                swatch.setStyleSheet(f"background:{hx};border:1px solid #64748b;border-radius:4px")
                val_lbl.setText(hx.upper())
                self._apply_ui_appearance()
            sld.valueChanged.connect(_on_val)
            _on_val(sld.value())
            row.addWidget(lbl)
            row.addWidget(sld, 1)
            row.addWidget(swatch)
            row.addWidget(val_lbl)
            uv.addLayout(row)
            return sld

        self.ui_left_sld = _make_color_slider_row("Left Pane Color:", "ui_left_hue", 0)
        self.ui_right_sld = _make_color_slider_row("Right Pane Color:", "ui_right_hue", 0)
        self.ui_main_sld = _make_color_slider_row("Main Background Color:", "ui_main_hue", 0)

        tr_row = QHBoxLayout()
        tr_row.setSpacing(10)
        tr_lbl = QLabel("Transparency:")
        tr_lbl.setFixedWidth(165)
        tr_lbl.setStyleSheet("color:#e2e8f0;font-size:12px;font-weight:bold;background:transparent")
        self.ui_alpha_sld = QSlider(Qt.Orientation.Horizontal)
        self.ui_alpha_sld.setRange(25, 100)
        self.ui_alpha_sld.setValue(int(self.state.get("ui_opacity_pct", 100)))
        self.ui_alpha_val = QLabel(f"{self.ui_alpha_sld.value()}%")
        self.ui_alpha_val.setFixedWidth(64)
        self.ui_alpha_val.setStyleSheet("color:#38bdf8;font-size:11px;font-weight:bold;background:transparent")
        def _on_alpha(v: int):
            self.state["ui_opacity_pct"] = int(v)
            save_state(self.state)
            self.ui_alpha_val.setText(f"{int(v)}%")
            self._apply_ui_appearance()
        self.ui_alpha_sld.valueChanged.connect(_on_alpha)
        tr_row.addWidget(tr_lbl)
        tr_row.addWidget(self.ui_alpha_sld, 1)
        tr_row.addSpacing(36)
        tr_row.addWidget(self.ui_alpha_val)
        uv.addLayout(tr_row)

        br_row = QHBoxLayout()
        br_row.setSpacing(10)
        br_lbl = QLabel("Brightness:")
        br_lbl.setFixedWidth(165)
        br_lbl.setStyleSheet("color:#e2e8f0;font-size:12px;font-weight:bold;background:transparent")
        self.ui_bright_sld = QSlider(Qt.Orientation.Horizontal)
        self.ui_bright_sld.setRange(30, 160)
        self.ui_bright_sld.setValue(int(self.state.get("ui_brightness_pct", 100)))
        self.ui_bright_val = QLabel(f"{self.ui_bright_sld.value()}%")
        self.ui_bright_val.setFixedWidth(64)
        self.ui_bright_val.setStyleSheet("color:#38bdf8;font-size:11px;font-weight:bold;background:transparent")
        def _on_bright(v: int):
            self.state["ui_brightness_pct"] = int(v)
            save_state(self.state)
            self.ui_bright_val.setText(f"{int(v)}%")
            for sld, key in ((self.ui_left_sld, "ui_left_hue"), (self.ui_right_sld, "ui_right_hue"), (self.ui_main_sld, "ui_main_hue")):
                sld.blockSignals(True)
                sld.valueChanged.emit(sld.value())
                sld.blockSignals(False)
            self._apply_ui_appearance()
        self.ui_bright_sld.valueChanged.connect(_on_bright)
        br_row.addWidget(br_lbl)
        br_row.addWidget(self.ui_bright_sld, 1)
        br_row.addSpacing(36)
        br_row.addWidget(self.ui_bright_val)
        uv.addLayout(br_row)

        rst_row = QHBoxLayout()
        rst_row.addStretch(1)
        rst_ui_btn = QPushButton("Reset Default Colors & Opacity")
        rst_ui_btn.setStyleSheet("background:#1e293b;color:#38bdf8;border:1px solid #334155;padding:5px 12px;border-radius:5px;font-size:11px")
        def _reset_ui():
            self.ui_left_sld.setValue(0)
            self.ui_right_sld.setValue(0)
            self.ui_main_sld.setValue(0)
            self.ui_alpha_sld.setValue(100)
            self.ui_bright_sld.setValue(100)
        rst_ui_btn.clicked.connect(_reset_ui)
        rst_row.addWidget(rst_ui_btn)
        uv.addLayout(rst_row)

        lay.addSpacing(10)
        lay.addWidget(ui_box)
        lay.addStretch()
        return pg

    def _slider_val_to_rgb(self, val: int, key: str):
        import colorsys
        br = max(0.3, min(1.6, int(self.state.get("ui_brightness_pct", 100)) / 100.0))
        if val <= 0:
            r, g, b = {"ui_left_hue": (24, 27, 36), "ui_right_hue": (19, 22, 32), "ui_main_hue": (17, 19, 26)}.get(key, (24, 27, 36))
        elif val <= 30:
            t = val / 30.0
            r = int(17 + t * 55)
            g = int(19 + t * 62)
            b = int(26 + t * 76)
        else:
            hue = ((val - 31) % 330) / 330.0
            sat = 0.65 if key == "ui_main_hue" else 0.75
            lum = 0.18 if key == "ui_main_hue" else 0.23
            rf, gf, bf = colorsys.hls_to_rgb(hue, lum, sat)
            r, g, b = int(rf * 255), int(gf * 255), int(bf * 255)
        r = max(0, min(255, int(r * br)))
        g = max(0, min(255, int(g * br)))
        b = max(0, min(255, int(b * br)))
        return r, g, b

    def _slider_val_to_hex(self, val: int, key: str) -> str:
        r, g, b = self._slider_val_to_rgb(val, key)
        return f"#{r:02x}{g:02x}{b:02x}"

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter, QColor
        mr, mg, mb = getattr(self, "_main_bg_rgba", (17, 19, 26, 255))[:3]
        ma = getattr(self, "_main_bg_rgba", (17, 19, 26, 255))[3]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(mr, mg, mb, ma))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(self.rect(), 10, 10)
        super().paintEvent(event)

    def _apply_ui_appearance(self):
        lr, lg, lb = self._slider_val_to_rgb(int(self.state.get("ui_left_hue", 0)), "ui_left_hue")
        rr, rg, rb = self._slider_val_to_rgb(int(self.state.get("ui_right_hue", 0)), "ui_right_hue")
        mr, mg, mb = self._slider_val_to_rgb(int(self.state.get("ui_main_hue", 0)), "ui_main_hue")
        alpha_pct = max(25, min(100, int(self.state.get("ui_opacity_pct", 100))))
        a_f = round(alpha_pct / 100.0, 3)
        a_card = round(min(1.0, a_f * 0.92), 3)
        self._main_bg_rgba = (mr, mg, mb, int(round(a_f * 255)))
        if not hasattr(self, "_base_window_qss"):
            self._base_window_qss = self.styleSheet()
        self.setStyleSheet(
            self._base_window_qss +
            f" QWidget#mainRoot{{background:transparent;}}"
            f" QGroupBox{{background-color:rgba({rr},{rg},{rb},{a_card});border:1px solid rgba(71,85,105,{max(0.35, a_f)});border-radius:8px;margin-top:6px;padding-top:26px;padding-bottom:10px;padding-left:12px;padding-right:12px;font-weight:bold;color:#38bdf8}}"
        )
        if hasattr(self, "nav_frame"):
            self.nav_frame.setStyleSheet(
                f"QFrame#navFrame{{background-color:rgba({lr},{lg},{lb},{a_f});border:1px solid rgba(71,85,105,{max(0.35, a_f)});border-radius:10px}}"
            )
        if hasattr(self, "page_scroll"):
            self.page_scroll.setStyleSheet(
                f"QScrollArea{{background-color:rgba({rr},{rg},{rb},{a_f});border:1px solid rgba(71,85,105,{max(0.35, a_f)});border-radius:10px;padding:6px}} "
                "QScrollArea > QWidget > QWidget{background:transparent} "
                "QScrollBar:vertical{background:rgba(15,23,42,0.5);width:8px;border-radius:4px} "
                "QScrollBar::handle:vertical{background:#334155;border-radius:4px}"
            )
        self.repaint()

    def _build_h2_lcd_page(self) -> QWidget:
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox("")
        box.setStyleSheet("QGroupBox{padding-top:8px;margin-top:0px}")
        v = QVBoxLayout(box)

        h2_top = QHBoxLayout(); h2_top.setSpacing(8); h2_top.setContentsMargins(0, 0, 0, 2)
        h2_title = QLabel("HydroShift II LCD Studio (480x480 • 1cbe:a034)")
        h2_title.setStyleSheet("color:#38bdf8;font-size:13px;font-weight:bold;background:transparent")
        is_sq = (self.state.get("h2_canvas_shape", "round") == "square")
        self.h2_canvas_btn = QPushButton("Canvas: Square" if is_sq else "Canvas: Round")
        self.h2_canvas_btn.setFixedHeight(24)
        self.h2_canvas_btn.setStyleSheet("QPushButton{background:#16a34a;color:#ffffff;font-weight:500;padding:4px 12px;border-radius:5px}QPushButton:hover{background:#15803d}")
        self.h2_canvas_btn.clicked.connect(self.on_h2_canvas_shape_clicked)
        h2_top.addWidget(h2_title); h2_top.addStretch(1); h2_top.addWidget(self.h2_canvas_btn)
        v.addLayout(h2_top)

        prev_row = QHBoxLayout()
        self.h2_preview_lbl = QLabel("480x480 Live Preview")
        self.h2_preview_lbl.setFixedSize(210, 210)
        self.h2_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        _sh_qss = f"background:#090d16;border:3px solid #334155;border-radius:{10 if is_sq else 105}px;color:#64748b;font-size:11px"
        self.h2_preview_lbl.setStyleSheet(_sh_qss)
        if hasattr(self, "h2_preview_lbl_bot"): self.h2_preview_lbl_bot.setStyleSheet(_sh_qss)
        prev_row.addStretch()
        prev_row.addWidget(self.h2_preview_lbl)
        prev_row.addStretch()
        v.addLayout(prev_row)

        r1 = QHBoxLayout()
        self.h2_mode_cb = QComboBox()
        self.h2_mode_cb.addItems(("Live CPU + GPU Gauge", "Custom Image", "Pass-Through (Untouched)", "Live Desktop Mirror"))
        self.h2_mode_cb.setCurrentIndex({"telemetry": 0, "image": 1, "idle": 2, "desktop": 3}.get(self.state.get("h2_lcd_mode", "telemetry"), 0))
        self.h2_mode_cb.currentIndexChanged.connect(self.on_h2_mode_changed)

        self.h2_rot_cb = QComboBox()
        self.h2_rot_cb.addItems(("0°", "90°", "180°", "270°"))
        self.h2_rot_cb.setCurrentIndex((int(self.state.get("h2_lcd_rotation", 0)) // 90) % 4)
        self.h2_rot_cb.currentIndexChanged.connect(self.on_h2_rot_changed)

        self.h2_img_btn = QPushButton("Upload Image...")
        self.h2_img_btn.setStyleSheet("background:#0284c7;color:#fff")
        self.h2_img_btn.clicked.connect(self.pick_h2_image)
        self.h2_mcu_btn = QPushButton("Reset 480 MCU")
        self.h2_mcu_btn.setStyleSheet("background:#b45309;color:#fff;font-weight:500")
        self.h2_mcu_btn.clicked.connect(self.on_h2_mcu_reset_clicked)
        self.tl_mcu_btn = QPushButton("Reset MCU 400")
        self.tl_mcu_btn.setStyleSheet("background:#b45309;color:#fff;font-weight:500")
        self.tl_mcu_btn.clicked.connect(self.on_tl_mcu_reset_clicked)
        r1.addWidget(self.h2_mode_cb); r1.addWidget(self.h2_rot_cb); r1.addWidget(self.h2_img_btn); r1.addSpacing(44); r1.addWidget(self.tl_mcu_btn)
        v.addLayout(r1)

        self.h2_desk_bar = QWidget()
        self.h2_desk_bar.setStyleSheet("background:transparent")
        dl = QHBoxLayout(self.h2_desk_bar); dl.setContentsMargins(0, 0, 0, 0); dl.setSpacing(8)
        dlbl = QLabel("Desktop Region:"); dlbl.setStyleSheet("font-size:12px;color:#38bdf8;font-weight:bold;background:transparent")
        self.h2_desk_target_cb = QComboBox()
        self.h2_desk_target_cb.addItems(("Center of Screen", "Follow Mouse Cursor", "Full Screen Fit"))
        self.h2_desk_target_cb.setCurrentIndex({"center": 0, "mouse": 1, "full": 2}.get(self.state.get("h2_desk_target", "full"), 2))
        self.h2_desk_target_cb.currentIndexChanged.connect(self.on_h2_desk_cfg_changed)
        self.h2_desk_size_cb = QComboBox()
        self.h2_desk_size_cb.addItems(("480×480 (1:1)", "720×720", "960×960", "1200×1200"))
        self.h2_desk_size_cb.setCurrentIndex({480: 0, 720: 1, 960: 2, 1200: 3}.get(int(self.state.get("h2_desk_size", 720)), 1))
        self.h2_desk_size_cb.currentIndexChanged.connect(self.on_h2_desk_cfg_changed)
        dl.addWidget(dlbl); dl.addWidget(self.h2_desk_target_cb, 1); dl.addWidget(self.h2_desk_size_cb, 1)
        self.h2_desk_bar.setVisible(self.state.get("h2_lcd_mode") == "desktop")
        v.addWidget(self.h2_desk_bar)

        r_thm = QHBoxLayout()
        tl_lbl = QLabel("AIO Built-In Theme"); tl_lbl.setFixedWidth(125); tl_lbl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.h2_theme_cb = QComboBox()
        self.h2_theme_cb.addItems(["0: Off / Custom USB", "Theme 1: red back (Animated)"] + [f"Theme {i}" for i in range(2, 13)])
        self.h2_theme_cb.setCurrentIndex(int(self.state.get("h2_wireless_theme", 0)))
        self.h2_theme_cb.currentIndexChanged.connect(self.on_h2_theme_changed)
        self._h2_bind_locked = bool(self.state.get("bind_locked", False))
        self.h2_lock_btn = QPushButton("Bind Unlock " if self._h2_bind_locked else "Bind Lock ")
        self.h2_lock_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.h2_lock_btn.setIcon(QIcon(str(SUITE_DIR / ("lock_closed.svg" if self._h2_bind_locked else "lock_open.svg"))))
        self.h2_lock_btn.setIconSize(QSize(22, 22))
        self.h2_lock_btn.setStyleSheet(f"background:{'#0284c7' if self._h2_bind_locked else '#d97706'};color:#fff;font-weight:bold;font-size:14px")
        self.h2_lock_btn.clicked.connect(self.on_h2_lock_clicked)
        self.h2_bind_btn = QPushButton("Bind 480 LCD")
        self.h2_bind_btn.setStyleSheet("background:#16a34a;color:#fff;font-weight:bold")
        self.h2_bind_btn.clicked.connect(lambda: self.on_h2_bind_clicked(True))
        self.h2_unbind_btn = QPushButton("Unbind 480 LCD")
        self.h2_unbind_btn.setStyleSheet("background:#dc2626;color:#fff;font-weight:bold")
        self.h2_unbind_btn.clicked.connect(lambda: self.on_h2_bind_clicked(False))
        r_thm.addWidget(tl_lbl); r_thm.addWidget(self.h2_theme_cb, 1); r_thm.addSpacing(44); r_thm.addWidget(self.h2_mcu_btn)
        v.addLayout(r_thm)

        r_bind = QHBoxLayout()
        r_bind.setSpacing(8)
        r_bind.addWidget(self.h2_lock_btn, 1)
        r_bind.addWidget(self.h2_bind_btn, 1)
        r_bind.addWidget(self.h2_unbind_btn, 1)
        v.addLayout(r_bind)

        r_rot = QHBoxLayout()
        r_rot.setSpacing(8)
        is_desk = (self.state.get("h2_lcd_mode") == "desktop")
        self.h2_desk_btn = QPushButton("Desktop Mode: ON ●" if is_desk else "Desktop Mode")
        self.h2_desk_btn.setCheckable(True)
        self.h2_desk_btn.setChecked(is_desk)
        self.h2_desk_btn.setStyleSheet("background:#a855f7;color:#ffffff;border:2px solid #4ade80;font-weight:500" if is_desk else "background:#9333ea;color:#ffffff;font-weight:500")
        self.h2_desk_btn.clicked.connect(self.on_h2_desktop_btn_clicked)
        r_rot.addWidget(self.h2_desk_btn, 1)
        self.h2_bind_state_lbl = QLabel("Beacon: Checking...")
        self.h2_bind_state_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.h2_bind_state_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#94a3b8;background:transparent")
        r_rot.addWidget(self.h2_bind_state_lbl, 1)
        self.h2_rot_right_btn = QPushButton("⟳ Rotate 90° Right")
        self.h2_rot_right_btn.setStyleSheet("background:#0284c7;color:#fff;font-weight:bold")
        self.h2_rot_right_btn.clicked.connect(self.on_h2_rotate_right_clicked)
        r_rot.addWidget(self.h2_rot_right_btn, 1)
        v.addLayout(r_rot)

        self.h2_headless_hold_chk = QCheckBox("Headless Unbind Hold (Keep 480 LCD Unbound at System Boot)")
        self.h2_headless_hold_chk.setChecked(bool(self.state.get("h2_unbind_hold", False)))
        self.h2_headless_hold_chk.setStyleSheet("color:#facc15;font-weight:bold;font-size:12px;background:transparent")
        self.h2_headless_hold_chk.toggled.connect(self.on_h2_headless_hold_toggled)
        v.addWidget(self.h2_headless_hold_chk)

        r2 = QHBoxLayout()
        bl = QLabel("Brightness"); bl.setFixedWidth(70); bl.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.h2_br_sl = QSlider(Qt.Orientation.Horizontal); self.h2_br_sl.setRange(0, 100)
        cur_br = int(self.state.get("h2_lcd_brightness", 85))
        self.h2_br_sl.setValue(cur_br)
        self.h2_br_lbl = QLabel(f"{cur_br}%"); self.h2_br_lbl.setFixedWidth(40); self.h2_br_lbl.setStyleSheet("font-size:12px;background:transparent")
        self.h2_br_sl.valueChanged.connect(self.on_h2_brightness)
        r2.addWidget(bl); r2.addWidget(self.h2_br_sl); r2.addWidget(self.h2_br_lbl)
        v.addLayout(r2)

        r_rings = QHBoxLayout()
        self.h2_ring_style_cb = QComboBox()
        self.h2_ring_style_cb.addItems(("Split Half-Rings", "Single Solid Ring", "Minimal Ticks", "Tachometer Needle", "Speedometer Needle", "Analog Clock (Obsidian)", "Analog Clock (Chrono)", "Analog Clock (Skeleton)"))
        is_sp = bool(self.state.get("h2_lcd_split_rings", True))
        h2_rs = self.state.get("h2_lcd_ring_style", "dual_arcs" if is_sp else "solid_ring")
        self.h2_ring_style_cb.setCurrentIndex({"dual_arcs": 0, "solid_ring": 1, "minimal_ticks": 2, "tach_needle": 3, "speedo_needle": 4, "analog_clock_dark": 5, "analog_clock_chrono": 6, "analog_clock_skeleton": 7}.get(h2_rs, 0))
        self.h2_ring_style_cb.currentIndexChanged.connect(self.on_h2_ring_style_changed)

        self.h2_arc_mode_cb = QComboBox()
        opts = ("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU") if is_sp else ("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)")
        self.h2_arc_mode_cb.addItems(opts)
        if self.state.get("h2_lcd_arc_mode") in opts:
            self.h2_arc_mode_cb.setCurrentText(self.state["h2_lcd_arc_mode"])
        self.h2_arc_mode_cb.currentTextChanged.connect(self.on_h2_arc_mode_changed)

        b_clone = QPushButton("Copy TL Fan 1 Style")
        b_clone.setStyleSheet("background:#334155;color:#38bdf8;font-size:11px")
        b_clone.clicked.connect(self.clone_tl_to_h2)
        self.h2_coolant_chk = QCheckBox("Show Coolant"); self.h2_coolant_chk.setChecked(bool(self.state.get("h2_lcd_show_coolant", False))); self.h2_coolant_chk.setStyleSheet("color:#38bdf8;font-size:12px;font-weight:bold;background:transparent"); self.h2_coolant_chk.toggled.connect(self.on_h2_coolant_toggled); r_rings.addWidget(self.h2_ring_style_cb); r_rings.addWidget(self.h2_arc_mode_cb); r_rings.addWidget(self.h2_coolant_chk); r_rings.addWidget(b_clone)
        v.addLayout(r_rings)

        r_rc = QHBoxLayout()
        cols = self.state.setdefault("h2_lcd_colors", copy.deepcopy(DEFAULT_STATE["h2_lcd_colors"]))
        self.h2_ring_btns = {}
        for key, lbl in (("Solid Ring", "Solid"), ("Left Arc", "Left"), ("Right Arc", "Right")):
            rc, gc, bc = cols.get(key, [0, 180, 255])
            hx = f"#{rc:02x}{gc:02x}{bc:02x}".upper()
            btn = QPushButton(f"{lbl} {hx}")
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (rc+gc+bc)>380 else '#fff'}")
            btn.clicked.connect(lambda _=False, k=key, b=btn, l=lbl: self.pick_h2_color(k, b, l))
            r_rc.addWidget(btn)
            self.h2_ring_btns[key] = btn
        v.addLayout(r_rc)

        r_tk = QHBoxLayout()
        self.h2_tk_l_min = QPushButton("-"); self.h2_tk_l_min.setFixedSize(30, 28); self.h2_tk_l_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.h2_tk_l_min.clicked.connect(lambda: self.step_h2_tick_dim("h2_lcd_tick_len", -2, 4, 48))
        self.h2_tk_lbl = QLabel(f"H:{int(self.state.get('h2_lcd_tick_len', 12))}"); self.h2_tk_lbl.setFixedSize(42, 26); self.h2_tk_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.h2_tk_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8")
        self.h2_tk_l_pls = QPushButton("+"); self.h2_tk_l_pls.setFixedSize(30, 28); self.h2_tk_l_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.h2_tk_l_pls.clicked.connect(lambda: self.step_h2_tick_dim("h2_lcd_tick_len", 2, 4, 48))
        self.h2_tk_h_box = QFrame(); self.h2_tk_h_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _hl2 = QHBoxLayout(self.h2_tk_h_box); _hl2.setContentsMargins(2, 1, 2, 1); _hl2.setSpacing(2)
        for _w in (self.h2_tk_l_min, self.h2_tk_lbl, self.h2_tk_l_pls): _hl2.addWidget(_w)

        self.h2_tk_w_min = QPushButton("-"); self.h2_tk_w_min.setFixedSize(30, 28); self.h2_tk_w_min.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.h2_tk_w_min.clicked.connect(lambda: self.step_h2_tick_dim("h2_lcd_tick_width", -1, 1, 16))
        self.h2_tk_w_lbl = QLabel(f"W:{int(self.state.get('h2_lcd_tick_width', 3))}"); self.h2_tk_w_lbl.setFixedSize(40, 26); self.h2_tk_w_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.h2_tk_w_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8")
        self.h2_tk_w_pls = QPushButton("+"); self.h2_tk_w_pls.setFixedSize(30, 28); self.h2_tk_w_pls.setStyleSheet("font-size:15px;font-weight:bold;padding:0px"); self.h2_tk_w_pls.clicked.connect(lambda: self.step_h2_tick_dim("h2_lcd_tick_width", 1, 1, 16))
        self.h2_tk_w_box = QFrame(); self.h2_tk_w_box.setStyleSheet("QFrame{border:1px solid #94a3b8;border-radius:6px;background:#0f172a}QLabel{border:none;background:transparent}QPushButton{border:none;background:transparent;color:#f8fafc}QPushButton:hover{background:#1e293b}")
        _wl2 = QHBoxLayout(self.h2_tk_w_box); _wl2.setContentsMargins(2, 1, 2, 1); _wl2.setSpacing(2)
        for _w in (self.h2_tk_w_min, self.h2_tk_w_lbl, self.h2_tk_w_pls): _wl2.addWidget(_w)

        trc, tgc, tbc = cols.get("Tick Color", [125, 211, 252])
        thx = f"#{trc:02x}{tgc:02x}{tbc:02x}".upper()
        self.h2_tk_col_btn = QPushButton(f"Tick {thx}")
        self.h2_tk_col_btn.setStyleSheet(f"background:{thx};color:{'#000' if (trc+tgc+tbc)>380 else '#fff'};font-weight:bold")
        self.h2_tk_col_btn.clicked.connect(lambda: self.pick_h2_color("Tick Color", self.h2_tk_col_btn, "Tick"))
        self.h2_ring_btns["Tick Color"] = self.h2_tk_col_btn
        self.h2_tk_col_btn.setFixedWidth(138); r_tk.addWidget(self.h2_tk_h_box); r_tk.addSpacing(6); r_tk.addWidget(self.h2_tk_w_box); r_tk.addSpacing(6); r_tk.addWidget(self.h2_tk_col_btn); r_tk.addStretch(1)
        v.addLayout(r_tk)

        r3 = QHBoxLayout()
        self.h2_font_target = QComboBox()
        self.h2_font_target.setFixedWidth(118); self.h2_font_target.addItems(["CPU Label", "CPU Temp", "CPU Load %", "GPU Label", "GPU Temp", "GPU Edge", "GPU Junc", "GPU Load %", "Pump RPM", "Clock", "Coolant", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"])
        self.h2_font_target.currentTextChanged.connect(self.on_h2_font_target_changed)
        fmap = self.state.setdefault("h2_lcd_fonts", copy.deepcopy(DEFAULT_STATE["h2_lcd_fonts"]))
        self.h2_pt_minus = QPushButton("−"); self.h2_pt_minus.setFixedSize(36, 32)
        self.h2_pt_minus.setStyleSheet("background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px")
        self.h2_pt_minus.clicked.connect(lambda: self.step_h2_font(-2))
        self.h2_pt_lbl = QLabel(f"{int(fmap.get('CPU Label', 26))} pt"); self.h2_pt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.h2_pt_lbl.setFixedWidth(54)
        self.h2_pt_lbl.setStyleSheet("font-size:13px;font-weight:bold;color:#38bdf8;background:transparent")
        self.h2_pt_plus = QPushButton("+"); self.h2_pt_plus.setFixedSize(36, 32)
        self.h2_pt_plus.setStyleSheet("background:#334155;color:#f8fafc;font-size:22px;font-weight:bold;padding:0px;padding-bottom:2px")
        self.h2_pt_plus.clicked.connect(lambda: self.step_h2_font(2))
        rc0, gc0, bc0 = cols.get("CPU Label", [148, 163, 184])
        hx0 = f"#{rc0:02x}{gc0:02x}{bc0:02x}".upper()
        self.h2_elem_col_btn = QPushButton(f"Color {hx0}")
        self.h2_elem_col_btn.setStyleSheet(f"background:{hx0};color:{'#000' if (rc0+gc0+bc0)>380 else '#fff'}")
        self.h2_elem_col_btn.clicked.connect(self.pick_h2_elem_color)
        self.h2_extra_top_cb = QComboBox(); self.h2_extra_top_cb.setFixedWidth(124); self.h2_extra_top_cb.addItems(["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "SSD °C", "CPU Watts", "GPU Watts", "Swap Used"]); saved_ex = self.state.get("h2_lcd_extra_items", [])
        if saved_ex and saved_ex[0] in ["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "SSD °C", "CPU Watts", "GPU Watts", "Swap Used"]: self.h2_extra_top_cb.setCurrentText(saved_ex[0])
        self.h2_extra_top_cb.currentTextChanged.connect(self.on_h2_extra_target_changed)
        def _vbar(hex_col: str):
            f = QFrame(); f.setFixedSize(4, 26); f.setStyleSheet(f"background:{hex_col};border-radius:2px;border:none"); return f
        r3.addWidget(_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.h2_font_target); r3.addSpacing(12); r3.addWidget(_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.h2_extra_top_cb); r3.addSpacing(10); r3.addWidget(_vbar("#38bdf8")); r3.addSpacing(5); r3.addWidget(self.h2_pt_minus); r3.addWidget(self.h2_pt_lbl); r3.addWidget(self.h2_pt_plus); r3.addSpacing(6); r3.addWidget(_vbar("#38bdf8")); r3.addStretch(); r3.addWidget(self.h2_elem_col_btn)
        v.addLayout(r3)

        r4 = QHBoxLayout()
        self.h2_pos_target = QComboBox()
        self.h2_pos_target.setFixedWidth(118); self.h2_pos_target.addItems(["CPU Label", "CPU Temp", "CPU Load %", "GPU Label", "GPU Temp", "GPU Edge", "GPU Junc", "GPU Load %", "Pump RPM", "Clock", "Coolant", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"])
        self.h2_pos_target.currentTextChanged.connect(self.on_h2_pos_target_changed)
        self.h2_extra_bot_cb = QComboBox(); self.h2_extra_bot_cb.setFixedWidth(124); self.h2_extra_bot_cb.addItems(["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "SSD °C", "CPU Watts", "GPU Watts", "Swap Used"])
        if len(saved_ex) > 1 and saved_ex[1] in ["None (Off)", "Coolant Temp", "CPU Freq", "GPU Freq", "RAM Used", "RAM Avail", "MB RAM Freq", "RAM MB °C", "VRAM Used", "VRAM Freq", "VRAM °C", "SSD °C", "CPU Watts", "GPU Watts", "Swap Used"]: self.h2_extra_bot_cb.setCurrentText(saved_ex[1])
        self.h2_extra_bot_cb.currentTextChanged.connect(self.on_h2_extra_target_changed)
        self.h2_font_target.setEnabled(self.h2_extra_top_cb.currentText() == "None (Off)")
        self.h2_pos_target.setEnabled(self.h2_extra_bot_cb.currentText() == "None (Off)")
        for sym, dx, dy in (("◀", -4, 0), ("▶", 4, 0), ("▲", 0, -4), ("▼", 0, 4)):
            b = QPushButton(sym); b.setFixedSize(34, 32)
            b.setStyleSheet("background:#334155;color:#f8fafc;font-size:15px;padding:0px")
            b.clicked.connect(lambda _=False, x=dx, y=dy: self.nudge_h2_pos(x, y))
            r4.addWidget(b) if sym != "◀" else (r4.addWidget(_vbar("#ef4444")), r4.addSpacing(5), r4.addWidget(self.h2_pos_target), r4.addSpacing(12), r4.addWidget(_vbar("#ef4444")), r4.addSpacing(5), r4.addWidget(self.h2_extra_bot_cb), r4.addSpacing(10), r4.addWidget(_vbar("#ef4444")), r4.addSpacing(5), r4.addWidget(b))
        r4.addSpacing(6); r4.addWidget(_vbar("#ef4444"))
        pmap = self.state.setdefault("h2_lcd_positions", copy.deepcopy(DEFAULT_STATE["h2_lcd_positions"]))
        x0, y0 = pmap.get("CPU Label", [160, 122])
        self.h2_xy_lbl = QLabel(f"{x0}, {y0}"); self.h2_xy_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); self.h2_xy_lbl.setFixedWidth(56)
        self.h2_xy_lbl.setStyleSheet("font-size:11px;font-weight:bold;color:#38bdf8;background:transparent")
        rst = QPushButton("Reset"); rst.setStyleSheet("background:#1e293b;color:#94a3b8;font-size:11px;border:1px solid #334155;padding:5px 8px")
        rst.clicked.connect(self.reset_h2_positions)
        r4.addWidget(self.h2_xy_lbl); r4.addStretch(); r4.addWidget(rst)
        v.addLayout(r4)

        r_pre_h2 = QHBoxLayout()
        pl_h2 = QLabel("Gauge Preset"); pl_h2.setFixedWidth(82); pl_h2.setStyleSheet("font-size:12px;color:#cbd5e1;background:transparent")
        self.h2_preset_cb = QComboBox()
        self.h2_preset_cb.addItems(list(self._get_gauge_presets().keys()))
        b_apply_h2 = QPushButton("Load"); b_apply_h2.setStyleSheet("background:#0284c7;color:#fff;padding:5px 10px")
        b_apply_h2.clicked.connect(self.apply_h2_preset)
        b_save_h2 = QPushButton("Save As..."); b_save_h2.setStyleSheet("background:#334155;color:#38bdf8;padding:5px 10px")
        b_save_h2.clicked.connect(lambda: self.save_new_preset("h2"))
        b_del_h2 = QPushButton("Del"); b_del_h2.setStyleSheet("background:#1e293b;color:#f87171;padding:5px 8px")
        b_del_h2.clicked.connect(lambda: self.delete_preset(self.h2_preset_cb))
        r_pre_h2.addWidget(pl_h2); r_pre_h2.addWidget(self.h2_preset_cb, 1); r_pre_h2.addWidget(b_apply_h2); r_pre_h2.addWidget(b_save_h2); r_pre_h2.addWidget(b_del_h2)
        v.addLayout(r_pre_h2)
        v.addSpacing(16)
        prev_bot_row = QHBoxLayout()
        self.h2_preview_lbl_bot = QLabel("480x480 Live Preview")
        self.h2_preview_lbl_bot.setFixedSize(210, 210)
        self.h2_preview_lbl_bot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.h2_preview_lbl_bot.setStyleSheet(f"background:#090d16;border:3px solid #334155;border-radius:{10 if is_sq else 105}px;color:#64748b;font-size:11px")
        prev_bot_row.addStretch()
        prev_bot_row.addWidget(self.h2_preview_lbl_bot)
        prev_bot_row.addStretch()
        v.addLayout(prev_bot_row)

        lay.addWidget(box)
        lay.addStretch()
        return pg

    def on_toggle_extra_lcds(self, checked: bool):
        self.extra_box.setVisible(checked)
        self.extra_toggle_btn.setText(f"{'▾' if checked else '▸'} Multi-Fan Quick Actions (Fan 2 – Fan 8)")

    def on_active_lcd_changed(self, idx: int):
        cfg = self._fan_lcd_cfg(idx)
        self.lcd_mode_cb.blockSignals(True)
        self.lcd_mode_cb.setCurrentIndex({"telemetry": 0, "image": 1, "idle": 2}.get(cfg["mode"], 0))
        self.lcd_mode_cb.blockSignals(False)
        self.lcd_rot_cb.blockSignals(True)
        self.lcd_rot_cb.setCurrentIndex((int(cfg["rotation"]) // 90) % 4)
        self.lcd_rot_cb.blockSignals(False)
        self.lcd_br_sl.blockSignals(True)
        self.lcd_br_sl.setValue(int(cfg["brightness"]))
        self.lcd_br_lbl.setText(f"{int(cfg['brightness'])}%")
        self.lcd_br_sl.blockSignals(False)
        is_sp = bool(cfg["split_rings"])
        self.ring_style_cb.blockSignals(True)
        self.ring_style_cb.setCurrentIndex(0 if is_sp else 1)
        self.ring_style_cb.blockSignals(False)
        self.arc_mode_cb.blockSignals(True)
        self.arc_mode_cb.clear()
        opts = ("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU") if is_sp else ("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)")
        self.arc_mode_cb.addItems(opts)
        if cfg["arc_mode"] in opts:
            self.arc_mode_cb.setCurrentText(cfg["arc_mode"])
        self.arc_mode_cb.blockSignals(False)
        cols = cfg["colors"]
        for key, btn, lbl in (("Solid Ring", self.solid_ring_btn, "Solid"), ("Left Arc", self.cpu_ring_btn, "Left"), ("Right Arc", self.gpu_ring_btn, "Right")):
            r, g, b = cols.get(key, [0, 180, 255])
            hx = f"#{r:02x}{g:02x}{b:02x}".upper()
            btn.setText(f"{lbl} {hx}")
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (r+g+b)>380 else '#fff'}")
        self.on_lcd_font_target_changed(self.lcd_font_target.currentText())
        self.on_lcd_pos_target_changed(self.lcd_pos_target.currentText())

    def clone_fan1_to_selected(self):
        idx = self.active_lcd_cb.currentIndex()
        if idx == 0:
            self.show_status("Already viewing Fan 1")
            return
        self._save_fan_lcd_cfg(idx, copy.deepcopy(self._fan_lcd_cfg(0)))
        self.on_active_lcd_changed(idx)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
        self.show_status(f"Cloned Fan 1 profile to Fan {idx + 1}")

    def clone_fan1_to_all(self):
        c1 = self._fan_lcd_cfg(0)
        for idx in range(1, 8):
            self._save_fan_lcd_cfg(idx, copy.deepcopy(c1))
            threading.Thread(target=lambda i=idx: self.push_lcd_frame(i), daemon=True).start()
        self.show_status("Applied Fan 1 style to Fans 2–8")

    def set_extra_fans_idle(self):
        for idx in range(1, 8):
            cfg = self._fan_lcd_cfg(idx)
            cfg["mode"] = "idle"
            self._save_fan_lcd_cfg(idx, cfg)
        self.show_status("Set Fans 2–8 to Pass-Through")

    def _build_tl_extra_render_items(self, cfg: dict) -> list:
        chosen = cfg.get("extra_items", [])
        if not chosen: return []
        ex = _get_extra_telemetry()
        cs = f"{self.live_coolant_c:.0f}°" if float(getattr(self, "live_coolant_c", 0.0) or 0.0) > 0 else "--"
        meta = {"Coolant Temp": (f"COOL {cs}", [200, 286], [34, 211, 238]), "CPU Freq": (f"CPU {ex.get('cpu_freq', '--')}", [120, 176], [125, 211, 252]), "GPU Freq": (f"GPU {ex.get('gpu_freq', '--')}", [280, 176], [216, 180, 254]), "RAM Used": (f"RAM {ex.get('ram_used', '--')}", [125, 244], [74, 222, 128]), "RAM Avail": (f"FREE {ex.get('ram_avail', '--')}", [275, 244], [167, 243, 208]), "MB RAM Freq": (f"MEM {ex.get('ram_freq', '--')}", [200, 244], [94, 234, 212]), "RAM MB °C": (f"RAM {ex.get('ram_temp', '--')}", [125, 264], [74, 222, 128]), "CPU Load %": (f"CPU {ex.get('cpu_load', '--')}", [120, 82], [56, 189, 248]), "GPU Load %": (f"GPU {ex.get('gpu_load', '--')}", [280, 82], [192, 132, 252]), "GPU Edge": (f"EDGE {ex.get('gpu_edge', '--')}", [280, 176], [244, 114, 182]), "GPU Junc": (f"JUNC {ex.get('gpu_junc', '--')}", [280, 196], [251, 146, 60]), "VRAM Used": (f"VRAM {ex.get('vram_used', '--')}", [280, 282], [244, 114, 182]), "VRAM Freq": (f"VMEM {ex.get('vram_freq', '--')}", [280, 216], [244, 114, 182]), "VRAM °C": (f"VRAM {ex.get('vram_temp', '--')}", [280, 264], [244, 114, 182]), "CPU Watts": (f"CPU {ex.get('cpu_power', '--')}", [120, 282], [251, 191, 36]), "GPU Watts": (f"GPU {ex.get('gpu_power', '--')}", [280, 305], [251, 146, 60]), "Swap Used": (f"SWAP {ex.get('swap_used', '--')}", [120, 305], [148, 163, 184]), "SSD 1 °C": (f"SSD1 {ex.get('ssd1_temp', '--')}", [134, 305], [56, 189, 248]), "SSD 2 °C": (f"SSD2 {ex.get('ssd2_temp', '--')}", [266, 305], [56, 189, 248]), "SSD 3 °C": (f"SSD3 {ex.get('ssd3_temp', '--')}", [134, 324], [56, 189, 248]), "SSD 4 °C": (f"SSD4 {ex.get('ssd4_temp', '--')}", [266, 324], [56, 189, 248]), "Uptime": (f"UP {ex.get('uptime', '--')}", [200, 340], [148, 163, 184])}
        return [(k, *meta[k]) for k in dict.fromkeys(chosen) if k in meta]
    def on_tl_extra_target_changed(self, txt: str):
        top_ex = self.tl_extra_top_cb.currentText(); bot_ex = self.tl_extra_bot_cb.currentText()
        self.lcd_font_target.setEnabled(top_ex == "None (Off)")
        self.lcd_pos_target.setEnabled(bot_ex == "None (Off)")
        idx = self.active_lcd_cb.currentIndex(); cfg = self._fan_lcd_cfg(idx)
        cfg["extra_items"] = [x for x in (self.tl_extra_top_cb.currentText(), self.tl_extra_bot_cb.currentText()) if x and x != "None (Off)"]
        if cfg["extra_items"] and cfg.get("mode") in ("custom_theme", "idle"):
            cfg["mode"] = "telemetry"
            if hasattr(self, "lcd_mode_cb"):
                self.lcd_mode_cb.blockSignals(True); self.lcd_mode_cb.setCurrentIndex(0); self.lcd_mode_cb.blockSignals(False)
        self._save_fan_lcd_cfg(idx, cfg)
        if txt and txt != "None (Off)": self._tl_active_font_target = txt; self._tl_active_pos_target = txt; self.on_lcd_font_target_changed(txt); self.on_lcd_pos_target_changed(txt)
        else: self._tl_active_font_target = self.lcd_font_target.currentText(); self._tl_active_pos_target = self.lcd_pos_target.currentText(); self.on_lcd_font_target_changed(self._tl_active_font_target); self.on_lcd_pos_target_changed(self._tl_active_pos_target)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
    def push_lcd_frame(self, fan_idx: int = 0, preview_only: bool = False):
        if getattr(self, "_tl_resetting", False):
            return
        cfg = self._fan_lcd_cfg(fan_idx)
        mode = cfg.get("mode", "idle")
        engs = self._all_lcd_engines()
        rot = int(cfg.get("rotation", 0))
        try:
            if mode == "custom_theme" and str(fan_idx) in self.state.get("tl_custom_themes", {}):
                jpg = render_custom_theme_jpg(self.state["tl_custom_themes"][str(fan_idx)], cpu_temp=self.last_cpu, gpu_temp=self.last_gpu, pump_rpm=self.live_pump_rpm, coolant_c=self.live_coolant_c, rotation=rot)
            elif mode == "image" and cfg.get("image"):
                jpg = TlLcdEngine.encode_image_file(cfg["image"], rotation=rot)
            elif mode != "idle":
                acc = self.state.get("tl_lcd_accent", [0, 180, 255])
                jpg = TlLcdEngine.render_telemetry_jpg(
                    self.last_cpu, self.last_gpu, self.live_pump_rpm, coolant_c=self.live_coolant_c, show_coolant=bool(cfg.get("show_coolant", False)),
                    accent=acc, rotation=rot, font_pts=cfg["fonts"],
                    positions=cfg["positions"], item_colors=cfg["colors"],
                    arc_mode=cfg["arc_mode"], split_rings=bool(cfg["split_rings"]),
                    extra_items=self._build_tl_extra_render_items(cfg),
                    ring_style=self.state.get("tl_lcd_ring_style", ""),
                    tick_len=int(self.state.get("tl_lcd_tick_len", 16)),
                    tick_width=int(self.state.get("tl_lcd_tick_width", 4))
                )
            else:
                jpg = None
            if jpg is not None:
                _tbp = max(0, min(100, int(cfg.get("brightness", 80))))
                if _tbp < 100:
                    try:
                        _tim = Image.open(io.BytesIO(jpg)).convert("RGB")
                        _tim = ImageEnhance.Brightness(_tim).enhance(0.0 if _tbp <= 0 else (0.14 + 0.86 * (_tbp / 100.0)))
                        _tob = io.BytesIO(); _tim.save(_tob, format="JPEG", quality=88); jpg = _tob.getvalue()
                    except Exception:
                        pass
                if not hasattr(self, "_last_tl_jpgs"):
                    self._last_tl_jpgs = {}
                self._last_tl_jpgs[fan_idx] = jpg
                if not preview_only and fan_idx < len(engs):
                    engs[fan_idx].send_jpeg_bytes(jpg)
        except Exception:
            pass

    def on_lcd_pos_target_changed(self, target: str):
        self._tl_active_pos_target = target
        if target in ("CPU Load %", "GPU Load %", "GPU Edge", "GPU Junc", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"):
            idx = self.active_lcd_cb.currentIndex(); cfg = self._fan_lcd_cfg(idx)
            if target not in cfg.setdefault('extra_items', []):
                cfg['extra_items'].append(target); self._save_fan_lcd_cfg(idx, cfg); threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
        cfg = self._fan_lcd_cfg(self.active_lcd_cb.currentIndex())
        x, y = cfg["positions"].get(target, [200, 200])
        self.pos_xy_lbl.setText(f"{x}, {y}")

    def nudge_lcd_pos(self, dx: int, dy: int):
        idx = self.active_lcd_cb.currentIndex()
        target = getattr(self, '_tl_active_pos_target', self.lcd_pos_target.currentText())
        cfg = self._fan_lcd_cfg(idx)
        x, y = cfg["positions"].get(target, [200, 200])
        nx, ny = max(30, min(370, int(x) + dx)), max(30, min(370, int(y) + dy))
        cfg["positions"][target] = [nx, ny]
        self.pos_xy_lbl.setText(f"{nx}, {ny}")
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def reset_lcd_positions(self):
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        cfg["positions"] = copy.deepcopy(DEFAULT_STATE["tl_lcd_positions"])
        x, y = cfg["positions"][self.lcd_pos_target.currentText()]
        self.pos_xy_lbl.setText(f"{x}, {y}")
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_lcd_font_target_changed(self, target: str):
        self._tl_active_font_target = target
        if target in ("CPU Load %", "GPU Load %", "GPU Edge", "GPU Junc", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"):
            idx = self.active_lcd_cb.currentIndex(); cfg = self._fan_lcd_cfg(idx)
            if target not in cfg.setdefault('extra_items', []):
                cfg['extra_items'].append(target); self._save_fan_lcd_cfg(idx, cfg); threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
        cfg = self._fan_lcd_cfg(self.active_lcd_cb.currentIndex())
        self.pt_val_lbl.setText(f"{int(cfg['fonts'].get(target, 48))} pt")
        rc, gc, bc = cfg["colors"].get(target, [248, 250, 252])
        hx = f"#{rc:02x}{gc:02x}{bc:02x}".upper()
        self.lcd_acc_btn.setText(f"Color {hx}")
        self.lcd_acc_btn.setStyleSheet(f"background:{hx};color:{'#000' if (rc+gc+bc)>380 else '#fff'}")

    def step_lcd_font(self, delta: int):
        idx = self.active_lcd_cb.currentIndex()
        target = getattr(self, '_tl_active_font_target', self.lcd_font_target.currentText())
        cfg = self._fan_lcd_cfg(idx)
        nxt = max(14, min(110, int(cfg["fonts"].get(target, 48)) + delta))
        cfg["fonts"][target] = nxt
        self.pt_val_lbl.setText(f"{nxt} pt")
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def step_tl_tick_dim(self, key: str, delta: int, lo: int, hi: int):
        def_v = 16 if key == "tl_lcd_tick_len" else 4
        nxt = max(lo, min(hi, int(self.state.get(key, def_v)) + delta))
        self.state[key] = nxt
        self.tl_tk_lbl.setText(f"H:{int(self.state.get('tl_lcd_tick_len', 16))}")
        self.tl_tk_w_lbl.setText(f"W:{int(self.state.get('tl_lcd_tick_width', 4))}")
        save_state(self.state)
        idx = self.active_lcd_cb.currentIndex()
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_ring_style_changed(self, r_idx: int):
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        is_split = (r_idx == 0)
        cfg["split_rings"] = is_split
        self.state["tl_lcd_ring_style"] = ("dual_arcs", "solid_ring", "minimal_ticks", "tach_needle", "speedo_needle", "analog_clock_dark", "analog_clock_chrono", "analog_clock_skeleton")[r_idx]
        self.arc_mode_cb.blockSignals(True); self.arc_mode_cb.clear()
        if is_split:
            self.arc_mode_cb.addItems(("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU"))
            cfg["arc_mode"] = "CPU / GPU"
        else:
            self.arc_mode_cb.addItems(("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)"))
            cfg["arc_mode"] = "CPU Temp"
        self.arc_mode_cb.setCurrentIndex(0); self.arc_mode_cb.blockSignals(False)
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_tl_coolant_toggled(self, checked: bool):
        idx = self.active_lcd_cb.currentIndex(); cfg = self._fan_lcd_cfg(idx); cfg["show_coolant"] = bool(checked); self._save_fan_lcd_cfg(idx, cfg); threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_arc_mode_changed(self, mode_str: str):
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        cfg["arc_mode"] = mode_str
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def pick_ring_color(self, ring_name: str, btn: QPushButton, short_lbl: str = ""):
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        rc, gc, bc = cfg["colors"].get(ring_name, [0, 180, 255])
        c = QColorDialog.getColor(QColor(rc, gc, bc), self, f"Choose Fan {idx + 1} {ring_name} Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            cfg["colors"][ring_name] = [nr, ng, nb]
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            btn.setText(f"{short_lbl or ring_name} {hx}")
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            self._save_fan_lcd_cfg(idx, cfg)
            threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def pick_lcd_accent(self):
        idx = self.active_lcd_cb.currentIndex()
        target = getattr(self, '_tl_active_font_target', self.lcd_font_target.currentText())
        cfg = self._fan_lcd_cfg(idx)
        rc, gc, bc = cfg["colors"].get(target, [248, 250, 252])
        QColorDialog.setCustomColor(0, QColor(rc, gc, bc)); c = QColorDialog.getColor(QColor(rc, gc, bc), self, f"Choose Fan {idx + 1} {target} Color", QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            cfg["colors"][target] = [nr, ng, nb]
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            self.lcd_acc_btn.setText(f"Color {hx}")
            self.lcd_acc_btn.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            self._save_fan_lcd_cfg(idx, cfg)
            threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_lcd_mode_changed(self, m_idx: int):
        idx = self.active_lcd_cb.currentIndex()
        modes = ("telemetry", "image", "idle")
        cfg = self._fan_lcd_cfg(idx)
        cfg["mode"] = modes[m_idx]
        self._save_fan_lcd_cfg(idx, cfg)
        if modes[m_idx] != "idle":
            threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_lcd_rot_changed(self, r_idx: int):
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        cfg["rotation"] = r_idx * 90
        self._save_fan_lcd_cfg(idx, cfg)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()

    def on_lcd_brightness(self, val: int):
        idx = self.active_lcd_cb.currentIndex()
        v = max(0, min(100, int(val)))
        self.lcd_br_lbl.setText(f"{v}%")
        cfg = self._fan_lcd_cfg(idx)
        cfg["brightness"] = v
        self._save_fan_lcd_cfg(idx, cfg)
        if not hasattr(self, "_tl_br_timer"):
            self._tl_br_timer = QTimer(self)
            self._tl_br_timer.setSingleShot(True)
            self._tl_br_timer.timeout.connect(self._flush_tl_brightness)
        self._tl_br_timer.start(110)

    def _flush_tl_brightness(self):
        idx = self.active_lcd_cb.currentIndex()
        v = int(self._fan_lcd_cfg(idx).get("brightness", 80))
        engs = self._all_lcd_engines()
        def _run():
            if idx < len(engs):
                hw_v = 0 if v <= 0 else (50 + int(round(v * 0.5)))
                engs[idx].set_brightness(hw_v)
            self.push_lcd_frame(idx)
        threading.Thread(target=_run, daemon=True).start()

    def pick_lcd_image(self):
        idx = self.active_lcd_cb.currentIndex()
        path, _ = QFileDialog.getOpenFileName(self, f"Select Image for TL LCD Fan {idx + 1}", str(pathlib.Path.home()), "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path:
            cfg = self._fan_lcd_cfg(idx)
            cfg["image"] = path
            cfg["mode"] = "image"
            self._save_fan_lcd_cfg(idx, cfg)
            self.lcd_mode_cb.blockSignals(True); self.lcd_mode_cb.setCurrentIndex(1); self.lcd_mode_cb.blockSignals(False)
            threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
            self.show_status(f"Sent image to TL LCD Fan {idx + 1}: {pathlib.Path(path).name}")

    def on_toggle_login_autostart(self, checked: bool):
        auto_dir = pathlib.Path.home() / ".config/autostart"
        desktop_file = auto_dir / "lianli-suite.desktop"
        if checked:
            auto_dir.mkdir(parents=True, exist_ok=True)
            desktop_file.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Lian Li Suite for Linux\n"
                "Comment=Standalone Fan, RGB & LCD Controller\n"
                f"Exec=/usr/bin/python3 {SUITE_DIR / 'main.py'}\n"
                "Terminal=false\n"
                "Categories=System;Settings;\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
            if hasattr(self, "status"): self.show_status("Enabled Desktop Login Autostart (~/.config/autostart/lianli-suite.desktop)")
        else:
            if desktop_file.exists():
                desktop_file.unlink()
            self.show_status("Disabled Desktop Login Autostart")

    def on_toggle_system_autostart(self, checked: bool):
        user_name = os.environ.get("USER", "lnx")
        unit_txt = (
            "[Unit]\n"
            "Description=Lian Li Standalone Suite Headless Boot Engine\n"
            "After=systemd-udev-settle.service\n\n"
            "[Service]\n"
            "Type=simple\n"
            f"User={user_name}\n"
            f"ExecStart=/usr/bin/python3 {SUITE_DIR / 'main.py'} --headless\n"
            "Restart=on-failure\n"
            "RestartSec=3\n\n"
            "[Install]\n"
            "WantedBy=multi-user.target\n"
        )
        if checked:
            tmp_u = pathlib.Path("/tmp/lianli-suite-boot.service")
            tmp_u.write_text(unit_txt)
            cmd = ["pkexec", "bash", "-c", "cp /tmp/lianli-suite-boot.service /etc/systemd/system/lianli-suite-boot.service && systemctl daemon-reload && systemctl enable --now lianli-suite-boot.service"]
        else:
            cmd = ["pkexec", "bash", "-c", "systemctl disable --now lianli-suite-boot.service 2>/dev/null || true; rm -f /etc/systemd/system/lianli-suite-boot.service && systemctl daemon-reload"]
        res = subprocess.run(cmd)
        if res.returncode == 0:
            self.state["sys_auto_prompted"] = True; save_state(self.state)
            if hasattr(self, "status"): self.show_status("Enabled System Boot Service (lianli-suite-boot.service)" if checked else "Disabled System Boot Service")
        else:
            self.sys_auto_chk.blockSignals(True)
            self.sys_auto_chk.setChecked(not checked)
            self.sys_auto_chk.blockSignals(False)
            self.state["sys_auto_prompted"] = True; save_state(self.state)
            if hasattr(self, "status"): self.show_status("System Boot Service change cancelled or failed")

    def _capture_h2_desktop_jpg(self, rot: int) -> bytes:
        import io
        from PIL import Image
        if not self.desk_mirror.is_running():
            self.desk_mirror.start()
        im = self.desk_mirror.get_frame()
        if im is None:
            raise RuntimeError("Waiting for GNOME ScreenCast frame")
        tgt = self.state.get("h2_desk_target", "full")
        box_sz = int(self.state.get("h2_desk_size", 720))
        sw, sh = im.size
        if tgt == "full":
            cw = ch = min(sw, sh)
            cx, cy = (sw - cw) // 2, (sh - ch) // 2
        elif tgt == "mouse":
            pos = QCursor.pos()
            cw = ch = min(box_sz, sw, sh)
            cx = max(0, min(sw - cw, int(pos.x()) - cw // 2))
            cy = max(0, min(sh - ch, int(pos.y()) - ch // 2))
        else:
            cw = ch = min(box_sz, sw, sh)
            cx, cy = (sw - cw) // 2, (sh - ch) // 2
        im = im.crop((cx, cy, cx + cw, cy + ch))
        if im.size != (480, 480):
            im = im.resize((480, 480), Image.Resampling.BILINEAR)
        if rot in (90, 180, 270):
            im = im.rotate(-rot, expand=False)
        for q in (76, 64, 52, 42, 32):
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=q)
            data = buf.getvalue()
            if len(data) <= 98000:
                return data
        return data

    def _build_h2_extra_render_items(self) -> list:
        chosen = self.state.get("h2_lcd_extra_items", [])
        if not chosen: return []
        ex = _get_extra_telemetry()
        cs = f"{self.live_coolant_c:.0f}°" if float(getattr(self, "live_coolant_c", 0.0) or 0.0) > 0 else "--"
        meta = {"Coolant Temp": (f"COOL {cs}", [240, 344], [34, 211, 238]), "CPU Freq": (f"CPU {ex.get('cpu_freq', '--')}", [145, 212], [125, 211, 252]), "GPU Freq": (f"GPU {ex.get('gpu_freq', '--')}", [335, 212], [216, 180, 254]), "RAM Used": (f"RAM {ex.get('ram_used', '--')}", [150, 292], [74, 222, 128]), "RAM Avail": (f"FREE {ex.get('ram_avail', '--')}", [330, 292], [167, 243, 208]), "MB RAM Freq": (f"MEM {ex.get('ram_freq', '--')}", [240, 292], [94, 234, 212]), "RAM MB °C": (f"RAM {ex.get('ram_temp', '--')}", [150, 316], [74, 222, 128]), "CPU Load %": (f"CPU {ex.get('cpu_load', '--')}", [145, 98], [56, 189, 248]), "GPU Load %": (f"GPU {ex.get('gpu_load', '--')}", [335, 98], [192, 132, 252]), "GPU Edge": (f"EDGE {ex.get('gpu_edge', '--')}", [335, 212], [244, 114, 182]), "GPU Junc": (f"JUNC {ex.get('gpu_junc', '--')}", [335, 236], [251, 146, 60]), "VRAM Used": (f"VRAM {ex.get('vram_used', '--')}", [335, 338], [244, 114, 182]), "VRAM Freq": (f"VMEM {ex.get('vram_freq', '--')}", [335, 260], [244, 114, 182]), "VRAM °C": (f"VRAM {ex.get('vram_temp', '--')}", [335, 316], [244, 114, 182]), "SSD °C": (f"SSD {ex.get('ssd_temp', '--')}", [240, 366], [56, 189, 248]), "CPU Watts": (f"CPU {ex.get('cpu_power', '--')}", [145, 338], [251, 191, 36]), "GPU Watts": (f"GPU {ex.get('gpu_power', '--')}", [335, 366], [251, 146, 60]), "Swap Used": (f"SWAP {ex.get('swap_used', '--')}", [145, 366], [148, 163, 184]), "Uptime": (f"UP {ex.get('uptime', '--')}", [240, 408], [148, 163, 184])}
        return [(k, *meta[k]) for k in dict.fromkeys(chosen) if k in meta]
    def on_h2_extra_target_changed(self, txt: str):
        self.h2_font_target.setEnabled(self.h2_extra_top_cb.currentText() == "None (Off)")
        self.h2_pos_target.setEnabled(self.h2_extra_bot_cb.currentText() == "None (Off)")
        items = [x for x in (self.h2_extra_top_cb.currentText(), self.h2_extra_bot_cb.currentText()) if x and x != "None (Off)"]
        self.state["h2_lcd_extra_items"] = items
        if items and self.state.get("h2_lcd_mode") not in ("telemetry", None):
            self.state["h2_lcd_mode"] = "telemetry"
            if hasattr(self, "h2_mode_cb"): self.h2_mode_cb.blockSignals(True); self.h2_mode_cb.setCurrentIndex(0); self.h2_mode_cb.blockSignals(False)
        if txt and txt != "None (Off)":
            self._h2_active_font_target = txt
            self._h2_active_pos_target = txt
            self.on_h2_font_target_changed(txt)
            self.on_h2_pos_target_changed(txt)
        else:
            self._h2_active_font_target = self.h2_font_target.currentText()
            self._h2_active_pos_target = self.h2_pos_target.currentText()
            self.on_h2_font_target_changed(self._h2_active_font_target)
            self.on_h2_pos_target_changed(self._h2_active_pos_target)
        save_state(self.state); threading.Thread(target=self.push_h2_frame, daemon=True).start()
    def push_h2_frame(self, preview_only: bool = False):
        if getattr(self, "_h2_resetting", False) or getattr(self, "_h2_rot_busy", False):
            return
        mode = self.state.get("h2_lcd_mode", "telemetry")
        if mode == "idle":
            return
        if preview_only:
            self._push_h2_frame_locked(mode, preview_only=True)
            return
        if not self._h2_push_lock.acquire(blocking=False):
            return
        try:
            self._push_h2_frame_locked(mode, preview_only=False)
        finally:
            self._h2_push_lock.release()

    def _push_h2_frame_locked(self, mode: str, preview_only: bool = False):
        rot = int(self.state.get("h2_lcd_rotation", 0))
        try:
            if mode == "custom_theme" and isinstance(self.state.get("h2_custom_theme"), dict):
                jpg = render_custom_theme_jpg(self.state["h2_custom_theme"], cpu_temp=self.last_cpu, gpu_temp=self.last_gpu, pump_rpm=self.live_pump_rpm, coolant_c=self.live_coolant_c, rotation=rot)
            elif mode == "desktop":
                jpg = self._capture_h2_desktop_jpg(rot)
            elif int(self.state.get("h2_wireless_theme", 0)) == 1:
                jpg = self.red_back.render_jpg(
                    self.last_cpu, self.last_gpu, self.live_pump_rpm,
                    getattr(self, "last_cpu_load", 25.0),
                    getattr(self, "last_gpu_load", 15.0),
                    getattr(self, "last_ram_pct", 35.0),
                    rotation=rot
                )
            elif mode == "image" and self.state.get("h2_lcd_image"):
                jpg = HydroShift2LcdEngine.encode_image_file(self.state["h2_lcd_image"], rotation=rot)
            else:
                jpg = HydroShift2LcdEngine.render_telemetry_jpg(
                    self.last_cpu, self.last_gpu, self.live_pump_rpm, coolant_c=self.live_coolant_c, show_coolant=bool(self.state.get("h2_lcd_show_coolant", False)),
                    rotation=rot,
                    font_pts=self.state.get("h2_lcd_fonts", DEFAULT_STATE["h2_lcd_fonts"]),
                    positions=self.state.get("h2_lcd_positions", DEFAULT_STATE["h2_lcd_positions"]),
                    item_colors=self.state.get("h2_lcd_colors", DEFAULT_STATE["h2_lcd_colors"]),
                    arc_mode=self.state.get("h2_lcd_arc_mode", "CPU / GPU"),
                    split_rings=bool(self.state.get("h2_lcd_split_rings", True)),
                    extra_items=self._build_h2_extra_render_items(),
                    ring_style=self.state.get("h2_lcd_ring_style", ""),
                    tick_len=int(self.state.get("h2_lcd_tick_len", 12)),
                    tick_width=int(self.state.get("h2_lcd_tick_width", 3)),
                )
            if self.h2_lcd.brightness < 100 and jpg:
                try:
                    _im = Image.open(io.BytesIO(jpg)).convert("RGB")
                    _bp = max(0, min(100, int(self.h2_lcd.brightness))); _im = ImageEnhance.Brightness(_im).enhance(0.0 if _bp <= 0 else (0.14 + 0.86 * (_bp / 100.0)))
                    _ob = io.BytesIO(); _im.save(_ob, format="JPEG", quality=88); jpg = _ob.getvalue()
                except Exception:
                    pass
            self._last_h2_jpg = jpg
            if not preview_only and not self.h2_lcd.send_jpeg_bytes(jpg):
                self.h2_lcd.initialized = False

        except Exception:
            pass

    @staticmethod
    def _find_usb_reset_targets(vid: str, pid: str):
        dev_dir = None
        for d in pathlib.Path("/sys/bus/usb/devices").iterdir():
            vf = d / "idVendor"
            pf = d / "idProduct"
            if vf.exists() and pf.exists():
                try:
                    if vf.read_text().strip().lower() == vid.lower() and pf.read_text().strip().lower() == pid.lower():
                        dev_dir = d.resolve()
                        break
                except Exception:
                    pass
        if dev_dir is None:
            return None, None, None
        dev_name = dev_dir.name
        parent = dev_dir.parent
        # Walk up if intermediate device is a built-in controller sub-hub (e.g. 1a86:8091) to reach switched parent hub port
        if (parent / "idVendor").exists() and (parent / "idProduct").exists():
            try:
                if parent.parent != pathlib.Path("/sys/bus/usb/devices") and (parent.parent / "idVendor").exists():
                    dev_dir = parent
                    parent = dev_dir.parent
            except Exception:
                pass
        cur_name = dev_dir.name
        port_disable = None
        if "-" in cur_name and "." in cur_name:
            hub_name, port_num = cur_name.rsplit(".", 1)
            for cand in parent.glob(f"{hub_name}:*/{hub_name}-port{port_num}/disable"):
                port_disable = str(cand)
                break
        elif cur_name.startswith("usb") is False and "-" in cur_name:
            bus_num, port_num = cur_name.split("-", 1)
            for cand in parent.glob(f"{bus_num}-0:*/usb{bus_num}-port{port_num}/disable"):
                port_disable = str(cand)
                break
        return dev_name, str(pathlib.Path("/sys/bus/usb/devices") / dev_name / "authorized"), port_disable

    def on_tl_mcu_reset_clicked(self):
        self._tl_resetting = True
        self.tl_mcu_btn.setEnabled(False)
        frames = ("◐", "◓", "◑", "◒")
        st = {"i": 0, "done": False, "ok": False, "dev": "TL LCD"}
        tmr = QTimer(self)
        def _tick():
            if st["done"]:
                tmr.stop()
                self.tl_mcu_btn.setEnabled(True)
                self.tl_mcu_btn.setText("Reset MCU 400")
                self.show_status(f"TL LCD ({st['dev']}) cold-booted & restored ✓" if st["ok"] else "TL LCD reset cancelled or device not found")
                return
            idx = st["i"]
            st["i"] = idx + 1
            self.tl_mcu_btn.setText(f"{frames[idx % 4]} Rebooting 400...")
        tmr.timeout.connect(_tick)
        _tick()
        tmr.start(100)
        dev_name, auth_path, port_dis = self._find_usb_reset_targets("1cbe", "0006")
        st["dev"] = dev_name or "1cbe:0006"
        self.show_status(f"Cutting USB power on {st['dev']} for 5s for full TL LCD cold reboot...", 14000)
        def _run():
            try:
                if not auth_path:
                    return
                time.sleep(0.4)
                self.tl_lcd.close()
                for _e in self.extra_lcds:
                    _e.close()
                if port_dis:
                    cmd = (
                        f"echo 0 > {auth_path} 2>/dev/null || true; "
                        f"echo 1 > {port_dis} && sleep 5.0 && echo 0 > {port_dis}; "
                        f"echo 1 > {auth_path} 2>/dev/null || true"
                    )
                else:
                    cmd = f"echo 0 > {auth_path} && sleep 3.5 && echo 1 > {auth_path}"
                r = subprocess.run(["pkexec", "sh", "-c", cmd], capture_output=True)
                time.sleep(4.5)
                self.tl_lcd.initialized = False
                self._tl_resetting = False
                for _fi in range(8):
                    if self._fan_lcd_cfg(_fi).get("mode") != "idle":
                        self.push_lcd_frame(_fi)
                st["ok"] = (r.returncode == 0)
            except Exception:
                st["ok"] = False
            finally:
                self._tl_resetting = False
                st["done"] = True
        threading.Thread(target=_run, daemon=True).start()

    def on_h2_mcu_reset_clicked(self):
        self.h2_mcu_btn.setEnabled(False)
        frames = ("◐", "◓", "◑", "◒")
        st = {"i": 0, "done": False, "ok": False, "dev": "480 LCD"}
        tmr = QTimer(self)
        def _tick():
            if st["done"]:
                tmr.stop()
                self.h2_mcu_btn.setEnabled(True)
                self.h2_mcu_btn.setText("Reset 480 MCU")
                self.show_status(f"480 LCD ({st['dev']}) blanked, reset & restored ✓" if st["ok"] else "480 LCD reset cancelled or device not found")
                return
            idx = st["i"]
            st["i"] = idx + 1
            self.h2_mcu_btn.setText(f"{frames[idx % 4]} Resetting 480...")
        tmr.timeout.connect(_tick)
        _tick()
        tmr.start(100)
        dev_name, auth_path, port_dis = self._find_usb_reset_targets("1cbe", "a034")
        st["dev"] = dev_name or "1cbe:a034"
        self.show_status(f"Blanking & resetting 480 LCD ({st['dev']})...", 12000)
        def _run():
            self._h2_resetting = True
            try:
                import io, fcntl
                from PIL import Image
                if not auth_path:
                    return
                with self._h2_push_lock:
                    blk = Image.new("RGB", (480, 480), (0, 0, 0))
                    b_io = io.BytesIO()
                    blk.save(b_io, format="JPEG", quality=50)
                    self.h2_lcd.send_jpeg_bytes(b_io.getvalue())
                    self.h2_lcd.set_brightness(0)
                    time.sleep(0.2)
                    bus_n = getattr(self.h2_lcd.dev, "bus", None)
                    addr_n = getattr(self.h2_lcd.dev, "address", None)
                    self.h2_lcd.close()
                    if bus_n is not None and addr_n is not None:
                        dev_node = f"/dev/bus/usb/{int(bus_n):03d}/{int(addr_n):03d}"
                        try:
                            fd = os.open(dev_node, os.O_WRONLY)
                            fcntl.ioctl(fd, 0x5514, 0)
                            os.close(fd)
                        except Exception:
                            pass
                    if port_dis and "." in st["dev"]:
                        cmd = (
                            f"echo 0 > {auth_path} 2>/dev/null || true; "
                            f"echo 1 > {port_dis} && sleep 4.5 && echo 0 > {port_dis}; "
                            f"echo 1 > {auth_path} 2>/dev/null || true"
                        )
                    else:
                        cmd = f"echo 0 > {auth_path} && sleep 2.5 && echo 1 > {auth_path}"
                    r = subprocess.run(["pkexec", "sh", "-c", cmd], capture_output=True)
                    time.sleep(2.0)
                    self.h2_lcd.initialized = False
                    self.h2_lcd.connect()
                    self.h2_lcd.ensure_init()
                    self.h2_lcd.set_brightness(int(self.state.get("h2_lcd_brightness", 100)))
                self._h2_resetting = False
                self.push_h2_frame()
                st["ok"] = (r.returncode == 0)
            except Exception:
                st["ok"] = False
            finally:
                self._h2_resetting = False
                st["done"] = True
        threading.Thread(target=_run, daemon=True).start()

    def on_h2_lock_clicked(self):
        next_lock = not getattr(self, "_h2_bind_locked", False)
        self.h2_lock_btn.setEnabled(False)
        frames = ("◐", "◓", "◑", "◒")
        st = {"i": 0, "done": False}
        tmr = QTimer(self)
        def _tick():
            if st["done"]:
                tmr.stop()
                self._h2_bind_locked = next_lock
                self.state["bind_locked"] = bool(next_lock)
                save_state(self.state)
                self.h2_lock_btn.setEnabled(True)
                if next_lock:
                    self.h2_lock_btn.setText("Bind Unlock ")
                    self.h2_lock_btn.setIcon(QIcon(str(SUITE_DIR / "lock_closed.svg")))
                    self.h2_lock_btn.setStyleSheet("background:#0284c7;color:#fff;font-weight:bold;font-size:14px")
                    self.show_status("Bind Locked ✓ (0x12 0x15 FF)")
                else:
                    self.h2_lock_btn.setText("Bind Lock ")
                    self.h2_lock_btn.setIcon(QIcon(str(SUITE_DIR / "lock_open.svg")))
                    self.h2_lock_btn.setStyleSheet("background:#d97706;color:#fff;font-weight:bold;font-size:14px")
                    self.show_status("Bind Unlocked ✓ (0x12 0x15 00)")
                return
            idx = st["i"]
            st["i"] = idx + 1
            glyph = frames[idx % 4]
            self.h2_lock_btn.setText(f"{glyph} Locking..." if next_lock else f"{glyph} Unlocking...")
        tmr.timeout.connect(_tick)
        _tick()
        tmr.start(90)
        def _run():
            try:
                self.engine.set_bind_lock(next_lock)
            finally:
                st["done"] = True
        threading.Thread(target=_run, daemon=True).start()

    def on_h2_headless_hold_toggled(self, checked: bool):
        self.state["h2_unbind_hold"] = bool(checked)
        self.engine.unbind_hold = bool(checked)
        save_state(self.state)
        self.show_status("Headless Unbind Hold ENABLED (480 LCD stays unbound at boot)" if checked else "Headless Unbind Hold DISABLED (480 LCD binds normally)")

    def on_h2_bind_clicked(self, bind: bool):
        self.state["h2_unbind_hold"] = (not bind)
        save_state(self.state)
        if hasattr(self, "h2_headless_hold_chk"):
            self.h2_headless_hold_chk.blockSignals(True)
            self.h2_headless_hold_chk.setChecked(not bind)
            self.h2_headless_hold_chk.blockSignals(False)
        btn = self.h2_bind_btn if bind else self.h2_unbind_btn
        other = self.h2_unbind_btn if bind else self.h2_bind_btn
        self.h2_lock_btn.setEnabled(False)
        self.h2_bind_btn.setEnabled(False)
        self.h2_unbind_btn.setEnabled(False)
        frames = ("◐", "◓", "◑", "◒")
        state_box = {"i": 0, "done": False, "ok": False}
        spin_tmr = QTimer(self)
        def _tick():
            if state_box["done"]:
                spin_tmr.stop()
                self.h2_lock_btn.setEnabled(True)
                self.h2_bind_btn.setEnabled(True)
                self.h2_unbind_btn.setEnabled(True)
                if state_box["ok"]:
                    if bind:
                        btn.setText("Bound ✓")
                        other.setText("Unbind 480 LCD")
                    else:
                        btn.setText("Unbound ✓")
                        other.setText("Bind 480 LCD")
                    self.show_status("Hardware confirmed: 480 LCD Bound ✓" if bind else "Hardware confirmed: 480 LCD Unbound ✓")
                    if bind:
                        self.h2_bind_state_lbl.setText("Beacon: Bound ✓")
                        self.h2_bind_state_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#4ade80;background:transparent")
                    else:
                        self.h2_bind_state_lbl.setText("Beacon: Unbound")
                        self.h2_bind_state_lbl.setStyleSheet("font-size:12px;font-weight:bold;color:#f87171;background:transparent")
                else:
                    btn.setText("Bind 480 LCD" if bind else "Unbind 480 LCD")
                    self.show_status("Bind/Unbind timed out waiting for AIO wireless beacon")
                return
            idx = state_box["i"]
            state_box["i"] = idx + 1
            glyph = frames[idx % 4]
            btn.setText(f"{glyph} Verifying...")
            flash_col = "#ffffff" if (idx % 2 == 0) else "#facc15"
            self.h2_bind_state_lbl.setText("Beacon: Checking...")
            self.h2_bind_state_lbl.setStyleSheet(f"font-size:12px;font-weight:bold;color:{flash_col};background:transparent")
        self.show_status("Binding 480 LCD (waiting for AIO wireless beacon)..." if bind else "Unbinding 480 LCD (waiting for AIO wireless beacon)...", 16000)
        spin_tmr.timeout.connect(_tick)
        _tick()
        spin_tmr.start(140)
        def _run():
            try:
                aio_mac = next((m for m, d in self.engine.devices.items() if d.get("is_aio")), "45:8f:75:e5:66:e1")
                state_box["ok"] = self.engine.bind_wireless_device(aio_mac, bind=bind, timeout_s=15.0)
            finally:
                state_box["done"] = True
        threading.Thread(target=_run, daemon=True).start()

    def on_h2_theme_changed(self, idx: int):
        self.state["h2_wireless_theme"] = int(idx)
        save_state(self.state)
        if idx == 1:
            self.red_back.ensure_loaded()
            if self.state.get("h2_lcd_mode") == "idle":
                self.h2_mode_cb.setCurrentIndex(0)
            threading.Thread(target=self.push_h2_frame, daemon=True).start()
            self.show_status("Theme 1: red back (Animated) ACTIVE ✓")
            return
        if idx == 0:
            threading.Thread(target=self.push_h2_frame, daemon=True).start()
        def _send():
            for mac_s, dev in list(self.engine.devices.items()):
                if dev.get("is_aio"):
                    for _ in range(3):
                        self.engine.set_aio_theme(mac_s, idx)
                        time.sleep(0.15)
        threading.Thread(target=_send, daemon=True).start()
        self.show_status(f"Sent HydroShift II Built-In Theme {idx} over Wireless RF")

    def on_h2_desk_cfg_changed(self, _idx: int):
        targets = ("center", "mouse", "full")
        sizes = (480, 720, 960, 1200)
        self.state["h2_desk_target"] = targets[self.h2_desk_target_cb.currentIndex()]
        self.state["h2_desk_size"] = sizes[self.h2_desk_size_cb.currentIndex()]
        save_state(self.state)
        if self.state.get("h2_lcd_mode") == "desktop":
            threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_desktop_btn_clicked(self):
        want_desk = (self.state.get("h2_lcd_mode") != "desktop")
        self.h2_mode_cb.setCurrentIndex(3 if want_desk else 0)

    def on_h2_mode_changed(self, idx: int):
        modes = ("telemetry", "image", "idle", "desktop")
        self.state["h2_lcd_mode"] = modes[idx]
        is_d = (modes[idx] == "desktop")
        if hasattr(self, "h2_desk_bar"):
            self.h2_desk_bar.setVisible(is_d)
        if hasattr(self, "h2_desk_btn"):
            self.h2_desk_btn.blockSignals(True)
            self.h2_desk_btn.setChecked(is_d)
            self.h2_desk_btn.setText("Desktop Mode: ON ●" if is_d else "Desktop Mode")
            self.h2_desk_btn.setStyleSheet("background:#a855f7;color:#ffffff;border:2px solid #4ade80;font-weight:500" if is_d else "background:#9333ea;color:#ffffff;font-weight:500")
            self.h2_desk_btn.blockSignals(False)
        self.show_status("480 LCD: Desktop Mode ACTIVE ●" if is_d else f"480 LCD mode: {modes[idx]}")
        save_state(self.state)
        if is_d:
            self.desk_mirror.start()
        else:
            self.desk_mirror.stop()
        if modes[idx] != "idle":
            threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_rotate_right_clicked(self):
        cur = int(self.state.get("h2_lcd_rotation", 0))
        nxt = (cur + 90) % 360
        self.h2_rot_cb.setCurrentIndex((nxt // 90) % 4)
        self.show_status(f"480 LCD rotated 90° right ({nxt}°)")

    def on_h2_canvas_shape_clicked(self):
        is_sq = (self.state.get("h2_canvas_shape", "round") != "square")
        self.state["h2_canvas_shape"] = "square" if is_sq else "round"
        save_state(self.state)
        self.h2_canvas_btn.setText("Canvas: Square" if is_sq else "Canvas: Round")
        _sh_qss = f"background:#090d16;border:3px solid #334155;border-radius:{10 if is_sq else 105}px;color:#64748b;font-size:11px"
        self.h2_preview_lbl.setStyleSheet(_sh_qss)
        if hasattr(self, "h2_preview_lbl_bot"):
            self.h2_preview_lbl_bot.setStyleSheet(_sh_qss)
        self.show_status(f"480 Preview Canvas: {'Square (Full 480×480)' if is_sq else 'Round (Circular Bezel)'}")

    def on_h2_rot_changed(self, idx: int):
        deg = (int(idx) % 4) * 90
        self.state["h2_lcd_rotation"] = deg
        save_state(self.state)
        gen = getattr(self, "_h2_rot_gen", 0) + 1
        self._h2_rot_gen = gen
        self._h2_rot_busy = True
        def _apply_h2_rot():
            try:
                time.sleep(0.25)
                if getattr(self, "_h2_rot_gen", 0) != gen:
                    return
                self.h2_lcd.set_rotation((deg + 90) % 360)
                time.sleep(0.05)
                self.h2_lcd.set_rotation(0)
                self._h2_rot_busy = False
                self.push_h2_frame()
            finally:
                if getattr(self, "_h2_rot_gen", 0) == gen:
                    self._h2_rot_busy = False
        threading.Thread(target=_apply_h2_rot, daemon=True).start()

    def on_h2_brightness(self, val: int):
        v = max(0, min(100, int(val)))
        self.h2_br_lbl.setText(f"{v}%")
        self.state["h2_lcd_brightness"] = v
        self.h2_lcd.brightness = v
        if not hasattr(self, "_h2_br_timer"):
            self._h2_br_timer = QTimer(self)
            self._h2_br_timer.setSingleShot(True)
            self._h2_br_timer.timeout.connect(self._flush_h2_brightness)
        self._h2_br_timer.start(110)

    def _flush_h2_brightness(self):
        v = int(self.state.get("h2_lcd_brightness", 85))
        save_state(self.state)
        def _run():
            with self._h2_push_lock:
                self.h2_lcd.brightness = v
                self._push_h2_frame_locked(self.state.get("h2_lcd_mode", "telemetry"))
        threading.Thread(target=_run, daemon=True).start()

    def pick_h2_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Image for HydroShift II LCD", str(pathlib.Path.home()), "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path:
            self.state["h2_lcd_image"] = path
            self.state["h2_lcd_mode"] = "image"
            save_state(self.state)
            self.h2_mode_cb.blockSignals(True); self.h2_mode_cb.setCurrentIndex(1); self.h2_mode_cb.blockSignals(False)
            threading.Thread(target=self.push_h2_frame, daemon=True).start()
            self.show_status(f"Sent image to HydroShift II LCD: {pathlib.Path(path).name}")

    def step_h2_tick_dim(self, key: str, delta: int, lo: int, hi: int):
        def_v = 12 if key == "h2_lcd_tick_len" else 3
        nxt = max(lo, min(hi, int(self.state.get(key, def_v)) + delta))
        self.state[key] = nxt
        self.h2_tk_lbl.setText(f"H:{int(self.state.get('h2_lcd_tick_len', 12))}")
        self.h2_tk_w_lbl.setText(f"W:{int(self.state.get('h2_lcd_tick_width', 3))}")
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_ring_style_changed(self, idx: int):
        is_sp = (idx == 0)
        self.state["h2_lcd_split_rings"] = is_sp
        self.state["h2_lcd_ring_style"] = ("dual_arcs", "solid_ring", "minimal_ticks", "tach_needle", "speedo_needle", "analog_clock_dark", "analog_clock_chrono", "analog_clock_skeleton")[idx]
        self.h2_arc_mode_cb.blockSignals(True); self.h2_arc_mode_cb.clear()
        opts = ("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU") if is_sp else ("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)")
        self.h2_arc_mode_cb.addItems(opts)
        self.state["h2_lcd_arc_mode"] = opts[0]
        self.h2_arc_mode_cb.setCurrentIndex(0); self.h2_arc_mode_cb.blockSignals(False)
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_coolant_toggled(self, checked: bool):
        self.state["h2_lcd_show_coolant"] = bool(checked); save_state(self.state); threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_arc_mode_changed(self, mode_str: str):
        self.state["h2_lcd_arc_mode"] = mode_str
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def pick_h2_color(self, key: str, btn: QPushButton, short_lbl: str):
        cols = self.state.setdefault("h2_lcd_colors", copy.deepcopy(DEFAULT_STATE["h2_lcd_colors"]))
        rc, gc, bc = cols.get(key, [0, 180, 255])
        c = QColorDialog.getColor(QColor(rc, gc, bc), self, f"Choose HydroShift II {key} Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            cols[key] = [nr, ng, nb]
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            btn.setText(f"{short_lbl} {hx}")
            btn.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            save_state(self.state)
            threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def on_h2_font_target_changed(self, target: str):
        self._h2_active_font_target = target
        if target in ("CPU Load %", "GPU Load %", "GPU Edge", "GPU Junc", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"):
            ex_list = self.state.setdefault("h2_lcd_extra_items", [])
            if target not in ex_list:
                ex_list.append(target)
                save_state(self.state)
                threading.Thread(target=self.push_h2_frame, daemon=True).start()
        fmap = self.state.setdefault("h2_lcd_fonts", copy.deepcopy(DEFAULT_STATE["h2_lcd_fonts"]))
        self.h2_pt_lbl.setText(f"{int(fmap.get(target, 48))} pt")
        cols = self.state.setdefault("h2_lcd_colors", copy.deepcopy(DEFAULT_STATE["h2_lcd_colors"]))
        rc, gc, bc = cols.get(target, [248, 250, 252])
        hx = f"#{rc:02x}{gc:02x}{bc:02x}".upper()
        self.h2_elem_col_btn.setText(f"Color {hx}")
        self.h2_elem_col_btn.setStyleSheet(f"background:{hx};color:{'#000' if (rc+gc+bc)>380 else '#fff'}")

    def step_h2_font(self, delta: int):
        target = getattr(self, '_h2_active_font_target', self.h2_font_target.currentText())
        fmap = self.state.setdefault("h2_lcd_fonts", copy.deepcopy(DEFAULT_STATE["h2_lcd_fonts"]))
        nxt = max(14, min(130, int(fmap.get(target, 48)) + delta))
        fmap[target] = nxt
        self.h2_pt_lbl.setText(f"{nxt} pt")
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def pick_h2_elem_color(self):
        target = getattr(self, '_h2_active_font_target', self.h2_font_target.currentText())
        self.pick_h2_color(target, self.h2_elem_col_btn, "Color")

    def on_h2_pos_target_changed(self, target: str):
        self._h2_active_pos_target = target
        if target in ("CPU Load %", "GPU Load %", "GPU Edge", "GPU Junc", "SSD 1 °C", "SSD 2 °C", "SSD 3 °C", "SSD 4 °C", "Uptime"):
            ex_list = self.state.setdefault("h2_lcd_extra_items", [])
            if target not in ex_list:
                ex_list.append(target)
                save_state(self.state)
                threading.Thread(target=self.push_h2_frame, daemon=True).start()
        pmap = self.state.setdefault("h2_lcd_positions", copy.deepcopy(DEFAULT_STATE["h2_lcd_positions"]))
        x, y = pmap.get(target, [240, 240])
        self.h2_xy_lbl.setText(f"{x}, {y}")

    def nudge_h2_pos(self, dx: int, dy: int):
        target = getattr(self, '_h2_active_pos_target', self.h2_pos_target.currentText())
        pmap = self.state.setdefault("h2_lcd_positions", copy.deepcopy(DEFAULT_STATE["h2_lcd_positions"]))
        x, y = pmap.get(target, [240, 240])
        nx, ny = max(36, min(444, int(x) + dx)), max(36, min(444, int(y) + dy))
        pmap[target] = [nx, ny]
        self.h2_xy_lbl.setText(f"{nx}, {ny}")
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def reset_h2_positions(self):
        self.state["h2_lcd_positions"] = copy.deepcopy(DEFAULT_STATE["h2_lcd_positions"])
        x, y = self.state["h2_lcd_positions"][self.h2_pos_target.currentText()]
        self.h2_xy_lbl.setText(f"{x}, {y}")
        save_state(self.state)
        threading.Thread(target=self.push_h2_frame, daemon=True).start()

    def clone_tl_to_h2(self):
        c1 = self._fan_lcd_cfg(0)
        self.state["h2_lcd_split_rings"] = bool(c1["split_rings"])
        self.state["h2_lcd_arc_mode"] = c1["arc_mode"]
        self.state["h2_lcd_colors"] = copy.deepcopy(c1["colors"])
        self.state["h2_lcd_fonts"] = {k: int(round(v * 1.2)) for k, v in c1["fonts"].items()}
        self.state["h2_lcd_positions"] = {k: [int(round(xy[0] * 1.2)), int(round(xy[1] * 1.2))] for k, xy in c1["positions"].items()}
        save_state(self.state)
        for key, lbl in (("Solid Ring", "Solid"), ("Left Arc", "Left"), ("Right Arc", "Right")):
            r, g, b = self.state["h2_lcd_colors"].get(key, [0, 180, 255])
            hx = f"#{r:02x}{g:02x}{b:02x}".upper()
            self.h2_ring_btns[key].setText(f"{lbl} {hx}")
            self.h2_ring_btns[key].setStyleSheet(f"background:{hx};color:{'#000' if (r+g+b)>380 else '#fff'}")
        self.on_h2_font_target_changed(self.h2_font_target.currentText())
        self.on_h2_pos_target_changed(self.h2_pos_target.currentText())
        threading.Thread(target=self.push_h2_frame, daemon=True).start()
        self.show_status("Copied TL Fan 1 Gauge Style (400->480 scaled) to HydroShift II LCD!")

    def _get_gauge_presets(self) -> dict:
        presets = self.state.setdefault("gauge_presets", copy.deepcopy(DEFAULT_STATE["gauge_presets"]))
        if not presets:
            presets.update(copy.deepcopy(DEFAULT_STATE["gauge_presets"]))
        return presets

    def _refresh_preset_combos(self, select_name: str = ""):
        names = list(self._get_gauge_presets().keys())
        for cb in (getattr(self, "tl_preset_cb", None), getattr(self, "h2_preset_cb", None)):
            if cb is not None:
                cur = select_name or cb.currentText()
                cb.blockSignals(True)
                cb.clear()
                cb.addItems(names)
                if cur in names:
                    cb.setCurrentText(cur)
                cb.blockSignals(False)

    def apply_tl_preset(self):
        name = self.tl_preset_cb.currentText()
        pre = copy.deepcopy(self._get_gauge_presets().get(name))
        if not pre:
            return
        idx = self.active_lcd_cb.currentIndex()
        cfg = self._fan_lcd_cfg(idx)
        if pre.get("custom_theme"):
            cfg["mode"] = "custom_theme"
            self.state.setdefault("tl_custom_themes", {})[str(idx)] = copy.deepcopy(pre["custom_theme"])
            self._save_fan_lcd_cfg(idx, cfg)
            self.on_active_lcd_changed(idx)
            threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
            self.show_status(f"Loaded custom theme preset '{name}' onto TL LCD Fan {idx + 1}")
            return
        cfg["mode"] = "telemetry"
        cfg["split_rings"] = bool(pre.get("split_rings", True))
        cfg["arc_mode"] = pre.get("arc_mode", "CPU / GPU")
        cfg["fonts"] = pre["fonts"]
        cfg["positions"] = pre["positions"]
        cfg["colors"] = pre["colors"]
        self._save_fan_lcd_cfg(idx, cfg)
        self.on_active_lcd_changed(idx)
        threading.Thread(target=lambda: self.push_lcd_frame(idx), daemon=True).start()
        self.show_status(f"Loaded gauge preset '{name}' onto TL LCD Fan {idx + 1}")

    def apply_h2_preset(self):
        name = self.h2_preset_cb.currentText()
        pre = copy.deepcopy(self._get_gauge_presets().get(name))
        if not pre:
            return
        if pre.get("custom_theme"):
            self.state["h2_lcd_mode"] = "custom_theme"
            self.state["h2_custom_theme"] = copy.deepcopy(pre["custom_theme"])
            if hasattr(self, "h2_mode_cb"):
                self.h2_mode_cb.blockSignals(True); self.h2_mode_cb.setCurrentIndex(4); self.h2_mode_cb.blockSignals(False)
            save_state(self.state)
            threading.Thread(target=self.push_h2_frame, daemon=True).start()
            self.show_status(f"Loaded custom theme preset '{name}' onto HydroShift II LCD (480x480)")
            return
        self.state["h2_lcd_mode"] = "telemetry"
        if hasattr(self, "h2_mode_cb"): self.h2_mode_cb.blockSignals(True); self.h2_mode_cb.setCurrentIndex(0); self.h2_mode_cb.blockSignals(False)
        self.state["h2_lcd_split_rings"] = bool(pre.get("split_rings", True))
        self.state["h2_lcd_arc_mode"] = pre.get("arc_mode", "CPU / GPU")
        self.state["h2_lcd_fonts"] = {k: int(round(v * 1.2)) for k, v in pre["fonts"].items()}
        self.state["h2_lcd_positions"] = {k: [int(round(xy[0] * 1.2)), int(round(xy[1] * 1.2))] for k, xy in pre["positions"].items()}
        self.state["h2_lcd_colors"] = pre["colors"]
        save_state(self.state)
        is_sp = bool(self.state["h2_lcd_split_rings"])
        self.h2_ring_style_cb.blockSignals(True); self.h2_ring_style_cb.setCurrentIndex(0 if is_sp else 1); self.h2_ring_style_cb.blockSignals(False)
        self.h2_arc_mode_cb.blockSignals(True); self.h2_arc_mode_cb.clear()
        opts = ("CPU / GPU", "GPU / CPU", "CPU / Pump", "CPU / Coolant", "Coolant / GPU") if is_sp else ("CPU Temp", "GPU Temp", "Pump RPM", "Coolant Temp", "Peak (CPU/GPU)")
        self.h2_arc_mode_cb.addItems(opts)
        if self.state["h2_lcd_arc_mode"] in opts:
            self.h2_arc_mode_cb.setCurrentText(self.state["h2_lcd_arc_mode"])
        self.h2_arc_mode_cb.blockSignals(False)
        for key, lbl in (("Solid Ring", "Solid"), ("Left Arc", "Left"), ("Right Arc", "Right")):
            r, g, b = self.state["h2_lcd_colors"].get(key, [0, 180, 255])
            hx = f"#{r:02x}{g:02x}{b:02x}".upper()
            self.h2_ring_btns[key].setText(f"{lbl} {hx}")
            self.h2_ring_btns[key].setStyleSheet(f"background:{hx};color:{'#000' if (r+g+b)>380 else '#fff'}")
        self.on_h2_font_target_changed(self.h2_font_target.currentText())
        self.on_h2_pos_target_changed(self.h2_pos_target.currentText())
        threading.Thread(target=self.push_h2_frame, daemon=True).start()
        self.show_status(f"Loaded gauge preset '{name}' onto HydroShift II LCD (480x480)")

    def save_new_preset(self, source: str):
        name, ok = QInputDialog.getText(self, "Save Gauge Preset", "Enter a name for this gauge layout & colors:")
        name = name.strip()
        if not ok or not name:
            return
        if source == "h2":
            entry = {
                "split_rings": bool(self.state.get("h2_lcd_split_rings", True)),
                "arc_mode": self.state.get("h2_lcd_arc_mode", "CPU / GPU"),
                "fonts": {k: int(round(v / 1.2)) for k, v in self.state["h2_lcd_fonts"].items()},
                "positions": {k: [int(round(xy[0] / 1.2)), int(round(xy[1] / 1.2))] for k, xy in self.state["h2_lcd_positions"].items()},
                "colors": copy.deepcopy(self.state["h2_lcd_colors"]),
            }
            if self.state.get("h2_lcd_mode") == "custom_theme" and self.state.get("h2_custom_theme"):
                entry["custom_theme"] = copy.deepcopy(self.state["h2_custom_theme"])
        else:
            idx = self.active_lcd_cb.currentIndex()
            cfg = self._fan_lcd_cfg(idx)
            entry = {
                "split_rings": bool(cfg["split_rings"]),
                "arc_mode": cfg["arc_mode"],
                "fonts": copy.deepcopy(cfg["fonts"]),
                "positions": copy.deepcopy(cfg["positions"]),
                "colors": copy.deepcopy(cfg["colors"]),
            }
            if cfg.get("mode") == "custom_theme" and str(idx) in self.state.get("tl_custom_themes", {}):
                entry["custom_theme"] = copy.deepcopy(self.state["tl_custom_themes"][str(idx)])
        self._get_gauge_presets()[name] = entry
        save_state(self.state)
        self._refresh_preset_combos(name)
        self.show_status(f"Saved gauge preset '{name}'!")

    def delete_preset(self, cb: QComboBox):
        name = cb.currentText()
        presets = self._get_gauge_presets()
        if len(presets) <= 1:
            self.show_status("Keep at least one gauge preset")
            return
        if name in presets:
            del presets[name]
            save_state(self.state)
            self._refresh_preset_combos()
            self.show_status(f"Deleted gauge preset '{name}'")

    def push_aio_ring_now(self):
        devs = self.engine.devices or self.engine.poll_devices()
        enabled = bool(self.state.get("aio_ring_enabled", True))
        col = self.state.get("aio_ring_color", list((0, 180, 255)))
        aio_devs = [m for m, d in devs.items() if d.get("is_aio")] or ["45:8f:75:e5:66:e1"]
        for mac_str in aio_devs:
            self.engine.set_aio_ring_rgb(mac_str, col, enabled=enabled)
        self.show_status(f"LCD Ring updated ({len(aio_devs)} AIO device(s))")

    def on_aio_toggle(self, checked: bool):
        self.state["aio_ring_enabled"] = bool(checked)
        save_state(self.state)
        threading.Thread(target=self.push_aio_ring_now, daemon=True).start()

    def pick_aio_color(self):
        rc, gc, bc = self.state.get("aio_ring_color", list((0, 180, 255)))
        c = QColorDialog.getColor(QColor(rc, gc, bc), self, "Choose HydroShift II LCD Ring Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            self.state["aio_ring_color"] = list((nr, ng, nb))
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            self.aio_btn.setText(hx)
            self.aio_btn.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            save_state(self.state)
            threading.Thread(target=self.push_aio_ring_now, daemon=True).start()

    def push_rgb_now(self, skip_tl: bool = False):
        mode = self.state.get("mode", "windows_hold")
        if mode == "windows_hold" and not self.state.get("fan_lights_off", False):
            self.restore_windows_preset()
            return
        _flo = bool(self.state.get("fan_lights_off", False))
        cols = self.state["windows_colors"] if mode == "windows_hold" else self.state["colors"]
        c = list((0, 0, 0)) if (_flo or mode == "off_center") else cols["Center"]
        i = list((0, 0, 0)) if mode in ("off_inner", "off_inner_outer") else cols["Inner"]
        o = list((0, 0, 0)) if mode in ("off_outer", "off_inner_outer") else cols["Outer"]
        devs = self.engine.devices or self.engine.poll_devices()
        sent = 0
        for mac_str, d in devs.items():
            if not d.get("is_aio") and not (skip_tl and mac_str == "cf:a5:87:e5:66:e1"):
                self.engine.set_zone_rgb(mac_str, c, i, o, brightness=_tl_ring_br_scale(self.state.get("rgb_effect_brightness", 100)), tl_enabled=bool(self.state.get("tl_enabled", True)), tl_color=self.state.get("tl_ring_color"), tl_brightness=_tl_ring_br_scale(self.state.get("tl_ring_brightness", 100)), per_fan_zones=self._build_per_fan_slice_for_mac(devs, mac_str, mode))
                sent += 1
        if not skip_tl:
            self.show_status(f"RF RGB sent to {sent} fan group(s) [{mode}]")

    def push_tl_ring_now(self):
        tl_on = bool(self.state.get("tl_enabled", True))
        tl_col = self.state.get("tl_ring_color", list((0, 180, 255)))
        tl_br = _tl_ring_br_scale(self.state.get("tl_ring_brightness", 100))
        self.engine.set_zone_rgb("cf:a5:87:e5:66:e1", tl_col, tl_col, tl_col, tl_enabled=tl_on, tl_color=tl_col, tl_brightness=tl_br)
        self.show_status(f"TL Rear Ring updated ({'ON' if tl_on else 'OFF'}, {int(tl_br*100)}%)")

    def on_tl_brightness(self, val: int):
        v = max(0, min(100, int(val)))
        self.state["tl_ring_brightness"] = v
        self.tl_br_val.setText(f"{v}%")
        save_state(self.state)
        threading.Thread(target=self.push_tl_ring_now, daemon=True).start()

    def pick_tl_color(self):
        rc, gc, bc = self.state.get("tl_ring_color", list((0, 180, 255)))
        c = QColorDialog.getColor(QColor(rc, gc, bc), self, "Choose TL Rear Fan Frame Ring Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            self.state["tl_ring_color"] = list((nr, ng, nb))
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            self.tl_col_btn.setText(hx)
            self.tl_col_btn.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            save_state(self.state)
            threading.Thread(target=self.push_tl_ring_now, daemon=True).start()

    def _clear_fan_lights_off_for_all_on(self):
        if self.state.get("fan_lights_off", False):
            self.state["fan_lights_off"] = False
            if hasattr(self, "fan_lights_off_chk"):
                self.fan_lights_off_chk.blockSignals(True)
                self.fan_lights_off_chk.setChecked(False)
                self.fan_lights_off_chk.blockSignals(False)

    def on_fan_lights_off_toggled(self, checked: bool):
        self.state["fan_lights_off"] = bool(checked)
        save_state(self.state)
        self.show_status("Fan Lights Off OVERRIDE ENABLED (Center fan blades OFF; Inner/Outer rings active)" if checked else "Fan Lights Off override disabled (Center fan blades restored)")
        if self.state.get("rgb_effect_mode", "static") != "static":
            threading.Thread(target=self.push_hw_effect_now, daemon=True).start()
        else:
            threading.Thread(target=self.push_rgb_now, daemon=True).start()

    def on_tl_toggle(self, checked: bool):
        self.state["tl_enabled"] = bool(checked)
        save_state(self.state)
        threading.Thread(target=self.push_tl_ring_now, daemon=True).start()

    def restore_windows_preset(self):
        devs = self.engine.devices or self.engine.poll_devices()
        wcols = self.state.get("windows_colors", self.state["colors"])
        tl_on = bool(self.state.get("tl_enabled", True))
        sent = 0
        for mac_str, d in devs.items():
            if not d.get("is_aio"):
                self.engine.set_zone_rgb(mac_str, wcols["Center"], wcols["Inner"], wcols["Outer"], tl_enabled=tl_on, tl_color=self.state.get("tl_ring_color"), tl_brightness=_tl_ring_br_scale(self.state.get("tl_ring_brightness", 100)))
                sent += 1
        self.show_status(f"Applied Pass-Through Preset to {sent} fan group(s)")

    def save_windows_preset(self):
        self.state["windows_colors"] = copy.deepcopy(self.state["colors"])
        save_state(self.state)
        self.show_status("Saved current Center / Inner / Outer colors as Preset!")

    def on_mode(self, mv):
        self.state["mode"] = mv; save_state(self.state)
        if mv == "windows_hold":
            threading.Thread(target=self.restore_windows_preset, daemon=True).start()
        else:
            threading.Thread(target=self.push_rgb_now, daemon=True).start()

    def pick_color(self, sc):
        rc, gc, bc = self.state["colors"].get(sc)
        c = QColorDialog.getColor(QColor(rc, gc, bc), self, f"Choose {sc} Color", options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if c.isValid():
            nr, ng, nb = c.red(), c.green(), c.blue()
            self.state["colors"][sc] = list((nr, ng, nb))
            hx = f"#{nr:02x}{ng:02x}{nb:02x}".upper()
            b = self.swatches.get(sc); b.setText(hx); b.setStyleSheet(f"background:{hx};color:{'#000' if (nr+ng+nb)>380 else '#fff'}")
            save_state(self.state)
            if self.state.get("mode") == "windows_hold":
                self.radios.get("all_on").setChecked(True)
            else:
                threading.Thread(target=self.push_rgb_now, daemon=True).start()

    def add_curve_point(self, temp_c=None, duty_val=None):
        key = self._curve_target_key(); temps, duties = self._get_curve_temps_and_duties(key)
        if len(temps) >= 8: self.show_status("Maximum 8 dots per curve reached"); return
        if temp_c is None:
            _, bi = max((temps[i+1] - temps[i], i) for i in range(len(temps)-1))
            new_t = round((temps[bi] + temps[bi+1]) / 2.0, 1); new_d = int(round((duties[bi] + duties[bi+1]) / 2.0)); ins = bi + 1
        else:
            new_t = max(25.0, min(95.0, round(float(temp_c), 1))); new_d = max(15, min(100, int(duty_val)))
            ins = sum(1 for x in temps if x < new_t)
            if ins > 0 and abs(new_t - temps[ins-1]) < 2.0: new_t = round(temps[ins-1] + 2.0, 1)
            if ins < len(temps) and abs(temps[ins] - new_t) < 2.0: new_t = round((temps[ins-1] + temps[ins]) / 2.0, 1) if ins > 0 else round(temps[0] - 2.0, 1)
        temps.insert(ins, new_t); duties.insert(ins, new_d)
        self.state.setdefault("curve_temps", {})[key] = temps; self.state["curves"][key] = duties; save_state(self.state)
        self._rebuild_curve_sliders(); lo, hi = self._fan_rpm_bounds(key)
        self.curve_graph.set_data(temps, duties, is_pump=(key == "Pump"), min_rpm=lo, max_rpm=hi)
        self.show_status(f"Added dot ({len(temps)} dots total)")

    def remove_curve_point(self):
        key = self._curve_target_key(); temps, duties = self._get_curve_temps_and_duties(key)
        if len(temps) <= 3: self.show_status("Keep at least 3 dots on the curve"); return
        temps.pop(len(temps) - 2); duties.pop(len(duties) - 2)
        self.state.setdefault("curve_temps", {})[key] = temps; self.state["curves"][key] = duties; save_state(self.state)
        self._rebuild_curve_sliders(); lo, hi = self._fan_rpm_bounds(key)
        self.curve_graph.set_data(temps, duties, is_pump=(key == "Pump"), min_rpm=lo, max_rpm=hi)
        self.show_status(f"Removed dot ({len(temps)} dots total)")

    def identify_selected_fan(self):
        key = self._curve_target_key()
        target_mac = None
        is_pump = (key == "Pump")
        if is_pump:
            for mac_s, dev in self.engine.devices.items():
                if dev.get("is_aio"):
                    target_mac = mac_s
                    break
        elif key in self.engine.devices:
            target_mac = key
        if not target_mac:
            self.show_status("Select an active fan rack or Pump in the dropdown first")
            return
        self.id_fan_btn.setEnabled(False)
        box = {"done": False, "i": 0}
        frames = ("💡", "✨", "💡", "✨")
        self.show_status(f"Lighting up {self.combo.currentText()} in bright blue for 4 seconds...", 4500)
        def _flash():
            try:
                col = (0, 170, 255)
                t_end = time.monotonic() + 1.5
                while time.monotonic() < t_end:
                    if is_pump:
                        self.engine.set_aio_ring_rgb(target_mac, col, enabled=True)
                    else:
                        self.engine.set_zone_rgb(target_mac, col, col, col, brightness=1.0, tl_enabled=True, tl_color=col, tl_brightness=1.0)
                    rem = t_end - time.monotonic()
                    if rem <= 0:
                        break
                    time.sleep(min(0.5, rem))
            finally:
                try:
                    if is_pump and hasattr(self, "push_aio_ring_now"):
                        self.push_aio_ring_now()
                    elif hasattr(self, "push_rgb_now"):
                        self.push_rgb_now()
                except Exception:
                    pass
                box["done"] = True
        tmr = QTimer(self)
        def _tick():
            if box["done"]:
                tmr.stop()
                self.id_fan_btn.setEnabled(True)
                self.id_fan_btn.setText("Identify Fan")
                self.show_status(f"Finished identifying {self.combo.currentText()} ✓")
                return
            idx = box["i"]
            box["i"] = idx + 1
            self.id_fan_btn.setText(f"{frames[idx % 4]} Lighting...")
        tmr.timeout.connect(_tick)
        _tick()
        tmr.start(250)
        threading.Thread(target=_flash, daemon=True).start()

    def calibrate_selected_fan(self):
        key = self._curve_target_key()
        if key == "Pump": self.show_status("Pump max RPM is fixed at 3180 RPM"); return
        self.cal_fan_btn.setEnabled(False); self.cal_fan_btn.setText("Calibrating (12s)...")
        self.calibrating_mac = key; box = {"done": False, "max_r": 0, "min_r": 0}
        def _measure():
            try:
                for _ in range(12): self.engine.set_fan_pwm(key, 100); time.sleep(0.5)
                rpms = [r for r in self.engine.poll_devices().get(key, {}).get("rpms", []) if r > 0]
                if rpms: box["max_r"] = int(max(rpms))
                for _ in range(12): self.engine.set_fan_pwm(key, 15); time.sleep(0.5)
                rpms2 = [r for r in self.engine.poll_devices().get(key, {}).get("rpms", []) if r > 0]
                if rpms2: box["min_r"] = int(min(rpms2))
            finally:
                self.calibrating_mac = None; self.push_curves_now(); box["done"] = True
        tmr = QTimer(self)
        def _poll():
            if box["done"]:
                tmr.stop(); self.cal_fan_btn.setEnabled(True); self.cal_fan_btn.setText("Calibrate Fan")
                if box["max_r"] > 500:
                    cal = self.state.setdefault("fan_calibration", {})
                    n_min = box["min_r"] if box["min_r"] > 200 else cal.get(key, {}).get("min", 380)
                    cal[key] = {"min": n_min, "max": box["max_r"]}; save_state(self.state)
                    self.on_curve_changed(self.combo.currentText())
                    self.show_status(f"Calibrated {self.combo.currentText()}: {n_min} RPM min -> {box['max_r']} RPM max ✓")
        tmr.timeout.connect(_poll); tmr.start(250); threading.Thread(target=_measure, daemon=True).start()

    def on_graph_point_dragged(self, idx: int, temp_c: float, duty_val: int):
        key = self._curve_target_key(); temps, duties = self._get_curve_temps_and_duties(key)
        temps[idx], duties[idx] = round(float(temp_c), 1), int(duty_val)
        self.state.setdefault("curve_temps", {})[key] = temps; self.state["curves"][key] = duties
        self.tlbls[idx].setText(f"{int(round(temp_c))} °C")
        self.sliders[idx].blockSignals(True); self.sliders[idx].setValue(duty_val); self.sliders[idx].blockSignals(False)
        self.plbls[idx].setText(f"{duty_val}% (~{self._duty_to_rpm_for_key(key, duty_val)} RPM)")

    def apply_curve_preset(self, vals, name: str):
        key = self._curve_target_key(); self.state.setdefault("curve_temps", {})[key] = list(TEMP_POINTS)
        self.state["curves"][key] = list(vals)
        if key == "Fans":
            for m in list(self.state["curves"].keys()):
                if m not in ("Fans", "Pump"):
                    self.state["curves"].pop(m, None)
                    self.state.get("curve_temps", {}).pop(m, None)
        save_state(self.state); self._rebuild_curve_sliders()
        self.on_curve_changed(self.combo.currentText())
        threading.Thread(target=self.push_curves_now, daemon=True).start()
        self.show_status(f"Saved & applied '{name}' preset")

    def reset_selected_curve(self):
        key = self._curve_target_key()
        if key not in ("Fans", "Pump"):
            self.state["curves"].pop(key, None); self.state.setdefault("curve_temps", {}).pop(key, None); save_state(self.state)
            self._rebuild_curve_sliders(); self.on_curve_changed(self.combo.currentText())
        else:
            self.apply_curve_preset([28, 38, 52, 72, 100] if key == "Fans" else list((15, 20, 35, 65, 100)), "Default")

    def on_slider(self, idx, val):
        key = self._curve_target_key(); temps, cl = self._get_curve_temps_and_duties(key); cl[idx] = int(val); self.state["curves"][key] = cl
        self.plbls[idx].setText(f"{val}% (~{self._duty_to_rpm_for_key(key, int(val))} RPM)")
        if hasattr(self, "curve_graph"):
            lo, hi = self._fan_rpm_bounds(key); self.curve_graph.set_data(temps, cl, is_pump=(key == "Pump"), min_rpm=lo, max_rpm=hi)

    def on_curve_changed(self, _tgt):
        key = self._curve_target_key(); temps, vals = self._get_curve_temps_and_duties(key); is_pump = (key == "Pump")
        if len(vals) != len(self.sliders): self._rebuild_curve_sliders()
        for i, v in enumerate(vals):
            self.tlbls[i].setText(f"{int(round(temps[i]))} °C")
            self.sliders[i].blockSignals(True); self.sliders[i].setValue(v)
            self.plbls[i].setText(f"{v}% (~{self._duty_to_rpm_for_key(key, int(v))} RPM)"); self.sliders[i].blockSignals(False)
        if hasattr(self, "curve_graph"):
            lo, hi = self._fan_rpm_bounds(key); self.curve_graph.set_data(temps, vals, is_pump=is_pump, min_rpm=lo, max_rpm=hi)

    def push_curves_now(self):
        cpu_t = float(getattr(self, "last_cpu", 0.0) or read_cpu_temp())
        devs = self.engine.devices or self.engine.poll_devices()
        slinf_sorted = [m for m, d in sorted(devs.items()) if not d.get("is_aio") and m != "cf:a5:87:e5:66:e1"]
        b_map = self.state.get("reverse_blades", {})
        for mac_str, d in devs.items():
            if not d.get("is_aio"):
                _cv = self.state["curves"].get(mac_str, self.state["curves"]["Fans"])
                _ct = self.state.get("curve_temps", {}).get(mac_str, self.state.get("curve_temps", {}).get("Fans"))
                duty = interpolate_curve(cpu_t, _cv, _ct)
                if mac_str == "cf:a5:87:e5:66:e1" and (b_map.get("3") or b_map.get("4")):
                    duty = min(100, duty + 5)
                elif mac_str in slinf_sorted and b_map.get(str(slinf_sorted.index(mac_str))):
                    duty = min(100, duty + 5)
                self.engine.set_fan_pwm(mac_str, duty)

    def save_curve(self):
        key = self._curve_target_key(); temps, _ = self._get_curve_temps_and_duties(key)
        vals = [s.value() for s in self.sliders]
        self.state.setdefault("curve_temps", {})[key] = temps; self.state["curves"][key] = vals; save_state(self.state)
        if hasattr(self, "save_curve_btn"):
            self.save_curve_btn.setText("Saved & Applied ✓")
            QTimer.singleShot(1400, lambda: self.save_curve_btn.setText("Save && Apply Speed Curve"))
        threading.Thread(target=self.push_curves_now, daemon=True).start()
        self.show_status(f"Saved & applied {self.combo.currentText()} curve: {vals}")

    def hw_loop(self):
        self.engine.discover_master()
        self.h2_lcd.brightness = int(self.state.get("h2_lcd_brightness", 85))
        last_clock_sync = 0.0
        self.tl_lcd.set_brightness(int(self.state.get("tl_lcd_brightness", 80)))
        while not self.stop_flag:
            try:
                self.engine.unbind_hold = bool(self.state.get("h2_unbind_hold", False))
                cpu_t = read_cpu_temp()
                gpu_t = read_gpu_temp()
                _liq = self.h2_lcd.read_coolant_c()
                if _liq > 0:
                    self.live_coolant_c = _liq
                self.last_cpu = cpu_t
                self.last_gpu = gpu_t
                try:
                    self.live_pump_rpm = int(pathlib.Path("/sys/class/hwmon/hwmon2/fan2_input").read_text().strip())
                except Exception:
                    pass
                devs = self.engine.poll_devices()
                now_clk = time.monotonic()
                if (now_clk - last_clock_sync) >= 2.0:
                    self.engine.send_clock_sync(int(cpu_t), int(gpu_t) or 40)
                    last_clock_sync = now_clk
                interpolate_curve(cpu_t, self.state["curves"]["Fans"])
                pump_duty = interpolate_curve(cpu_t, self.state["curves"]["Pump"], self.state.get("curve_temps", {}).get("Pump"))
                for mac_str, d in devs.items():
                    if d.get("is_aio"):
                        if d.get("coolant_c", 0) > 0: self.live_coolant_c = float(d["coolant_c"])
                        _rf_rpm = d["rpms"][3]
                        if _rf_rpm > 0:
                            self.live_pump_rpm = _rf_rpm
                        else:
                            try:
                                self.live_pump_rpm = int(pathlib.Path("/sys/class/hwmon/hwmon2/fan2_input").read_text().strip())
                            except Exception:
                                pass
                        _tc = getattr(self, "_aio_theme_cnt", 0)
                        if _tc < 5 and self.engine.master_mac != b"\x00" * 6:
                            self.engine.set_aio_theme(mac_str, 0)
                            self._aio_theme_cnt = _tc + 1
                        self.engine.set_aio_pump(mac_str, pump_duty, int(cpu_t), int(gpu_t) or 40)
                    else:
                        _cv = self.state["curves"].get(mac_str, self.state["curves"]["Fans"])
                        _ct = self.state.get("curve_temps", {}).get(mac_str, self.state.get("curve_temps", {}).get("Fans"))
                        _nd = int(round(interpolate_curve(cpu_t, _cv, _ct)))
                        if not hasattr(self, "_last_sent_pwm"):
                            self._last_sent_pwm = {}
                        if abs(_nd - self._last_sent_pwm.get(mac_str, -999)) >= 2:
                            self.engine.set_fan_pwm(mac_str, _nd)
                            self._last_sent_pwm[mac_str] = _nd
                _now_wall = time.time()
                _last_wall = getattr(self, "_hw_last_wall", _now_wall)
                self._hw_last_wall = _now_wall
                if (_now_wall - _last_wall) > 5.0:
                    self._seen_rf_macs = set()
                    self._last_sent_pwm = {}
                    time.sleep(2.5)
                if devs:
                    if not hasattr(self, "_seen_rf_macs"):
                        self._seen_rf_macs = set()
                    cur_rf_macs = {m for m, d in devs.items() if not d.get("is_aio")}
                    newly_bound = cur_rf_macs - self._seen_rf_macs
                    if newly_bound:
                        self._seen_rf_macs.update(newly_bound)
                        time.sleep(1.2)
                        if self.state.get("rgb_effect_mode", "static") == "static":
                            self.push_rgb_now()
                        else:
                            self.push_hw_effect_now()
                    elif self.state.get("mode") != "windows_hold":
                        drifted = any(
                            (not d.get("is_aio"))
                            and (
                                d.get("effect_index") == b"\x00\x00\x00\x00"
                                or (
                                    bool(d.get("effect_index"))
                                    and bool(self.engine.desired_effects.get(m))
                                    and (d.get("effect_index") != self.engine.desired_effects.get(m))
                                )
                            )
                            for m, d in devs.items()
                        )
                        if self.state.get("rgb_effect_mode", "static") == "static":
                            if drifted:
                                self.push_rgb_now()
                        elif any((not d.get("is_aio")) and d.get("effect_index") == b"\x00\x00\x00\x00" for d in devs.values()):
                            self.push_hw_effect_now()
            except Exception as _ex:
                print("HW_LOOP_ERR:", repr(_ex), flush=True)
            time.sleep(1.0)

    def lcd_preview_loop(self):
        last_sec = -1
        while not self.stop_flag:
            try:
                cur_sec = int(time.time())
                if cur_sec != last_sec:
                    sel_tl = self.active_lcd_cb.currentIndex() if hasattr(self, "active_lcd_cb") else 0
                    if self._fan_lcd_cfg(sel_tl).get("mode") in ("telemetry", "custom_theme"):
                        self.push_lcd_frame(sel_tl, preview_only=True)
                    h2_m = self.state.get("h2_lcd_mode", "telemetry")
                    h2_t = int(self.state.get("h2_wireless_theme", 0))
                    if h2_m in ("telemetry", "custom_theme") and h2_t != 1:
                        self.push_h2_frame(preview_only=True)
                    last_sec = cur_sec
            except Exception:
                pass
            time.sleep(max(0.05, 1.02 - (time.time() % 1.0)))

    def lcd_loop(self):
        last_telem = 0.0
        while not self.stop_flag:
            try:
                now_m = time.monotonic()
                h2_m = self.state.get("h2_lcd_mode", "telemetry")
                h2_t = int(self.state.get("h2_wireless_theme", 0))
                if h2_m == "desktop" or (h2_m != "idle" and h2_t == 1):
                    self.push_h2_frame()
                if now_m - last_telem >= 2.2:
                    try:
                        with open("/proc/meminfo") as mf:
                            mi = {ln.split(":")[0]: int(ln.split(":")[1].strip().split()[0]) for ln in mf if ":" in ln}
                        if mi.get("MemTotal", 0) > 0:
                            self.last_ram_pct = 100.0 * (1.0 - mi.get("MemAvailable", 0) / float(mi["MemTotal"]))
                        with open("/proc/loadavg") as lf:
                            self.last_cpu_load = min(100.0, (float(lf.read().split()[0]) / max(1, os.cpu_count() or 8)) * 100.0)
                        for gp in pathlib.Path("/sys/class/drm").glob("card*/device/gpu_busy_percent"):
                            self.last_gpu_load = float(gp.read_text().strip())
                            break
                    except Exception:
                        pass
                    for _fi in range(max(1, len(self._all_lcd_engines()))):
                        if self._fan_lcd_cfg(_fi).get("mode") in ("telemetry", "custom_theme"):
                            threading.Thread(target=lambda idx=_fi: self.push_lcd_frame(idx), daemon=True).start()
                    if h2_m in ("telemetry", "custom_theme") and h2_t != 1:
                        threading.Thread(target=self.push_h2_frame, daemon=True).start()
                    last_telem = now_m
            except Exception:
                pass
            fast = (self.state.get("h2_lcd_mode") == "desktop") or (int(self.state.get("h2_wireless_theme", 0)) == 1 and self.state.get("h2_lcd_mode") != "idle")
            time.sleep(0.28 if fast else 1.0)

    def refresh_ui(self):
        self._refresh_curve_targets()
        if hasattr(self, "curve_graph"):
            key = self._curve_target_key()
            lr = int(getattr(self, "live_pump_rpm", 0) or 0) if key == "Pump" else (int(sum(r for r in self.engine.devices[key].get("rpms", []) if r > 0) / max(1, len([r for r in self.engine.devices[key].get("rpms", []) if r > 0]))) if key in self.engine.devices else int(sum(r for d in self.engine.devices.values() if not d.get("is_aio") for r in d.get("rpms", []) if r > 0) / max(1, len([r for d in self.engine.devices.values() if not d.get("is_aio") for r in d.get("rpms", []) if r > 0]))))
            self.curve_graph.set_live(getattr(self, "last_cpu", 0.0), lr)
        cnt = len(self.engine.devices)
        g_str = f"{self.last_gpu:.0f}°C" if self.last_gpu > 0 else "--"
        if hasattr(self, "h2_bind_state_lbl"):
            aio_d = self.engine.devices.get("45:8f:75:e5:66:e1") or next((d for d in self.engine.devices.values() if d.get("is_aio")), None)
            is_bound = False if bool(self.state.get("h2_unbind_hold", False)) else (bool(aio_d.get("bound")) if aio_d else True)
            if aio_d:
                bm = ":".join(f"{x:02x}" for x in aio_d.get("bound_master", b"\x00"*6))
                self.h2_bind_state_lbl.setText(f"Beacon: Bound ({bm}) ✓" if is_bound else "Beacon: Unbound (00:00:00:00:00:00)")
            else:
                self.h2_bind_state_lbl.setText("Beacon: Bound (Saved) ✓" if is_bound else "Beacon: Unbound (Saved)")
            self.h2_bind_state_lbl.setStyleSheet(f"font-size:12px;font-weight:bold;color:{'#4ade80' if is_bound else '#f87171'};background:transparent")
            if hasattr(self, "h2_bind_btn") and self.h2_bind_btn.isEnabled():
                if is_bound:
                    self.h2_bind_btn.setText("Bound ✓")
                    self.h2_bind_btn.setStyleSheet("background:#16a34a;color:#ffffff;border:2px solid #4ade80;font-weight:bold")
                    self.h2_unbind_btn.setText("Unbind 480 LCD")
                    self.h2_unbind_btn.setStyleSheet("background:#334155;color:#cbd5e1;font-weight:bold")
                else:
                    self.h2_unbind_btn.setText("Unbound ✓")
                    self.h2_unbind_btn.setStyleSheet("background:#b45309;color:#ffffff;border:2px solid #facc15;font-weight:bold")
                    self.h2_bind_btn.setText("Bind 480 LCD")
                    self.h2_bind_btn.setStyleSheet("background:#334155;color:#cbd5e1;font-weight:bold")
        if hasattr(self, "theme_designer"):
            _c_args = (getattr(self, "last_cpu", 44.0), getattr(self, "last_gpu", 39.0), int(getattr(self, "live_pump_rpm", 2300) or 2300), float(getattr(self, "live_coolant_c", 31.0) or 31.0))
            self.theme_designer.canvas.set_live(*_c_args)
            if hasattr(self.theme_designer, "canvas_bot"): self.theme_designer.canvas_bot.set_live(*_c_args)
        if hasattr(self, "tl_preview_lbl") and hasattr(self, "_last_tl_jpgs"):
            sel_idx = self.active_lcd_cb.currentIndex() if hasattr(self, "active_lcd_cb") else 0
            t_jpg = self._last_tl_jpgs.get(sel_idx)
            if t_jpg:
                tpx = QPixmap()
                if tpx.loadFromData(t_jpg, "JPG"):
                    sz = 204
                    tsc = tpx.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                    tcirc = QPixmap(sz, sz)
                    tcirc.fill(Qt.GlobalColor.transparent)
                    tpt = QPainter(tcirc)
                    tpt.setRenderHint(QPainter.RenderHint.Antialiasing)
                    tclip = QPainterPath()
                    tclip.addEllipse(0, 0, sz, sz)
                    tpt.setClipPath(tclip)
                    tpt.drawPixmap(0, 0, tsc)
                    tpt.end()
                    self.tl_preview_lbl.setPixmap(tcirc)
                    if hasattr(self, "tl_preview_lbl_bot"): self.tl_preview_lbl_bot.setPixmap(tcirc)
        if hasattr(self, "h2_preview_lbl") and getattr(self, "_last_h2_jpg", None):
            px = QPixmap()
            if px.loadFromData(self._last_h2_jpg, "JPG"):
                sz = 204
                scaled = px.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                circ = QPixmap(sz, sz)
                circ.fill(Qt.GlobalColor.transparent)
                pt = QPainter(circ)
                pt.setRenderHint(QPainter.RenderHint.Antialiasing)
                clip = QPainterPath()
                if self.state.get("h2_canvas_shape", "round") == "square":
                    clip.addRoundedRect(0, 0, sz, sz, 8, 8)
                else:
                    clip.addEllipse(0, 0, sz, sz)
                pt.setClipPath(clip)
                pt.drawPixmap(0, 0, scaled)
                pt.end()
                self.h2_preview_lbl.setPixmap(circ)
                if hasattr(self, "h2_preview_lbl_bot"): self.h2_preview_lbl_bot.setPixmap(circ)
        self.live.setText(f"CPU: {self.last_cpu:.0f}°C | GPU: {g_str} | Pump: {self.live_pump_rpm} | Devs: {cnt}")
        if hasattr(self, "_refresh_sysmon_page"):
            self._refresh_sysmon_page(cnt)

    def _schedule_win_geom_save(self):
        if not hasattr(self, "state"):
            return
        self.state["window_size"] = [int(self.width()), int(self.height())]
        self.state["window_pos"] = [int(self.x()), int(self.y())]
        if not hasattr(self, "_geom_save_tmr"):
            self._geom_save_tmr = QTimer(self)
            self._geom_save_tmr.setSingleShot(True)
            self._geom_save_tmr.timeout.connect(lambda: save_state(self.state))
        self._geom_save_tmr.start(500)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._pos_curve_tools()
        self._schedule_win_geom_save()

    def moveEvent(self, ev):
        super().moveEvent(ev)
        self._schedule_win_geom_save()

    def _init_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        self.tray = QSystemTrayIcon(QIcon(str(SUITE_DIR / "icon.png")), self)
        self.tray.setToolTip("Lian Li Suite for Linux")
        self.tray_menu = QMenu()
        self.tray_menu.setStyleSheet("QMenu{background:#0f172a;color:#e2e8f0;border:1px solid #334155;padding:4px}QMenu::item{padding:6px 18px;border-radius:4px}QMenu::item:selected{background:#0284c7;color:#fff}")
        act_toggle = QAction("Show / Hide Window", self)
        act_toggle.triggered.connect(self._toggle_tray_window)
        self.tray_menu.addAction(act_toggle)
        self.tray_menu.addSeparator()
        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self._quit_app)
        self.tray_menu.addAction(act_quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.MiddleClick,
        ):
            self._toggle_tray_window()

    def _toggle_tray_window(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def _quit_app(self):
        self._force_quit = True
        self.close()
        QApplication.quit()
        os._exit(0)

    def closeEvent(self, ev):
        if getattr(self, "tray", None) and self.tray.isVisible() and not getattr(self, "_force_quit", False):
            if hasattr(self, "state"):
                self.state["window_size"] = [int(self.width()), int(self.height())]
                save_state(self.state)
            self.hide()
            ev.ignore()
            return
        self.desk_mirror.stop()
        if hasattr(self, "state"):
            self.state["window_size"] = [int(self.width()), int(self.height())]
            save_state(self.state)
        self.stop_flag = True
        self.engine.close()
        self.tl_lcd.close()
        self.h2_lcd.close()
        for _eng in self.extra_lcds:
            _eng.close()
        pathlib.Path("/tmp/lianli-suite-gui.lock").unlink(missing_ok=True)
        ev.accept()

def run_headless():
    state = load_state()
    engine = WirelessEngine()
    lcds = [TlLcdEngine(i) for i in range(8)]
    h2_lcd = HydroShift2LcdEngine()
    h2_lcd.set_brightness(int(state.get("h2_lcd_brightness", 85)))
    engine.discover_master()
    engine.unbind_hold = bool(state.get("h2_unbind_hold", False))
    last_rgb = 0.0
    last_lcd = 0.0
    while True:
        if pathlib.Path("/tmp/lianli-suite-gui.lock").exists():
            engine.close()
            for _l in lcds:
                _l.close()
            h2_lcd.close()
            time.sleep(2.0)
            continue
        try:
            state = load_state()
            engine.unbind_hold = bool(state.get("h2_unbind_hold", False))
            cpu_t = read_cpu_temp()
            gpu_t = read_gpu_temp()
            coolant_c = h2_lcd.read_coolant_c()
            devs = engine.poll_devices()
            engine.send_clock_sync(int(cpu_t), int(gpu_t) or 40)
            interpolate_curve(cpu_t, state["curves"]["Fans"])
            pump_duty = interpolate_curve(cpu_t, state["curves"]["Pump"])
            pump_rpm = 0
            try:
                pump_rpm = int(pathlib.Path("/sys/class/hwmon/hwmon2/fan2_input").read_text().strip())
            except Exception:
                pass
            for mac_str, d in devs.items():
                if d.get("is_aio"):
                    if d.get("coolant_c", 0) > 0: coolant_c = float(d["coolant_c"])
                    if d["rpms"][3] > 0:
                        pump_rpm = d["rpms"][3]
                    engine.set_aio_pump(mac_str, pump_duty, int(cpu_t), int(gpu_t) or 40)
                    engine.set_aio_ring_rgb(mac_str, state.get("aio_ring_color", [0, 180, 255]), enabled=bool(state.get("aio_ring_enabled", True)))
                else:
                    _cv = state["curves"].get(mac_str, state["curves"]["Fans"])
                    _ct = state.get("curve_temps", {}).get(mac_str, state.get("curve_temps", {}).get("Fans"))
                    engine.set_fan_pwm(mac_str, interpolate_curve(cpu_t, _cv, _ct))
            now_m = time.monotonic()
            if devs and (now_m - last_rgb >= 25.0):
                mode = state.get("mode", "windows_hold")
                cols = state["windows_colors"] if mode == "windows_hold" else state["colors"]
                _flo = bool(state.get("fan_lights_off", False))
                c = [0, 0, 0] if (_flo or mode == "off_center") else cols["Center"]
                i = [0, 0, 0] if mode in ("off_inner", "off_inner_outer") else cols["Inner"]
                o = [0, 0, 0] if mode in ("off_outer", "off_inner_outer") else cols["Outer"]
                for mac_str, d in devs.items():
                    if not d.get("is_aio"):
                        engine.set_zone_rgb(mac_str, c, i, o, tl_enabled=bool(state.get("tl_enabled", True)), tl_color=state.get("tl_ring_color"), tl_brightness=_tl_ring_br_scale(state.get("tl_ring_brightness", 100)))
                last_rgb = now_m
            if now_m - last_lcd >= 2.0:
                for idx in range(8):
                    cfg = state if idx == 0 else state.get("extra_tl_lcds", {}).get(str(idx + 1), {})
                    m = cfg.get("tl_lcd_mode" if idx == 0 else "mode", "telemetry" if idx == 0 else "idle")
                    if m == "telemetry" and idx < len(lcds):
                        jpg = TlLcdEngine.render_telemetry_jpg(
                            cpu_t, gpu_t, pump_rpm, coolant_c=coolant_c, show_coolant=bool(cfg.get("tl_lcd_show_coolant" if idx == 0 else "show_coolant", False)),
                            accent=state.get("tl_lcd_accent", [0, 180, 255]),
                            rotation=int(cfg.get("tl_lcd_rotation" if idx == 0 else "rotation", 0)),
                            font_pts=cfg.get("tl_lcd_fonts" if idx == 0 else "fonts"),
                            positions=cfg.get("tl_lcd_positions" if idx == 0 else "positions"),
                            item_colors=cfg.get("tl_lcd_colors" if idx == 0 else "colors"),
                            arc_mode=cfg.get("tl_lcd_arc_mode" if idx == 0 else "arc_mode", "CPU / GPU"),
                            split_rings=bool(cfg.get("tl_lcd_split_rings" if idx == 0 else "split_rings", True)),
                        )
                        lcds[idx].send_jpeg_bytes(jpg)
                h2_mode = state.get("h2_lcd_mode", "telemetry")
                h2_rot = int(state.get("h2_lcd_rotation", 0))
                if h2_mode == "image" and state.get("h2_lcd_image"):
                    h2_lcd.send_jpeg_bytes(HydroShift2LcdEngine.encode_image_file(state["h2_lcd_image"], rotation=h2_rot))
                elif h2_mode == "telemetry":
                    h2_jpg = HydroShift2LcdEngine.render_telemetry_jpg(
                        cpu_t, gpu_t, pump_rpm, coolant_c=coolant_c, show_coolant=bool(state.get("h2_lcd_show_coolant", False)),
                        rotation=h2_rot,
                        font_pts=state.get("h2_lcd_fonts", DEFAULT_STATE["h2_lcd_fonts"]),
                        positions=state.get("h2_lcd_positions", DEFAULT_STATE["h2_lcd_positions"]),
                        item_colors=state.get("h2_lcd_colors", DEFAULT_STATE["h2_lcd_colors"]),
                        arc_mode=state.get("h2_lcd_arc_mode", "CPU / GPU"),
                        split_rings=bool(state.get("h2_lcd_split_rings", True)),
                        ring_style=state.get("h2_lcd_ring_style", ""),
                        tick_len=int(state.get("h2_lcd_tick_len", 12)),
                        tick_width=int(state.get("h2_lcd_tick_width", 3)),
                    )
                    h2_lcd.send_jpeg_bytes(h2_jpg)
                last_lcd = now_m
        except Exception:
            pass
        time.sleep(1.0)

if __name__ == "__main__":
    if "--headless" in sys.argv:
        run_headless()
    else:
        subprocess.Popen(["systemctl", "stop", "lianli-suite-boot.service"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pathlib.Path("/tmp/lianli-suite-gui.lock").write_text(str(os.getpid()))
        app = QApplication(sys.argv)
        app.setDesktopFileName("lianli-standalone")
        app.setWindowIcon(QIcon(str(SUITE_DIR / "icon.png")))
        app.setQuitOnLastWindowClosed(False)
        try:
            _apps = pathlib.Path.home() / ".local/share/applications"
            _apps.mkdir(parents=True, exist_ok=True)
            (_apps / "lianli-standalone.desktop").write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Lian Li Suite for Linux\n"
                "Comment=Direct USB/RF Fan, RGB & LCD Controller\n"
                f"Exec=/usr/bin/python3 {SUITE_DIR / 'main.py'}\n"
                f"Icon={SUITE_DIR / 'icon.png'}\n"
                "Terminal=false\n"
                "Categories=Utility;Settings;\n"
                "StartupWMClass=lianli-standalone\nStartupNotify=false\n"
            )
        except Exception:
            pass
        w = StandaloneSuite()
        if w.state.get("start_minimized_tray", False) and getattr(w, "tray", None) and "--show" not in sys.argv:
            w.hide()
        else:
            w.show()
        sys.exit(app.exec())
