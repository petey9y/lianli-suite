from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QBrush, QFont
from PyQt6.QtCore import Qt, QPointF, pyqtSignal

class CurveGraphWidget(QWidget):
    pointDragged = pyqtSignal(int, float, int)
    pointAdded = pyqtSignal(float, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(230)
        self.setMouseTracking(True)
        self.temps = list((30.0, 45.0, 60.0, 75.0, 85.0))
        self.duties = list((28, 38, 52, 72, 100))
        self.is_pump = False
        self.min_rpm = 380
        self.max_rpm = 2100
        self.live_temp = 0.0
        self.live_rpm = 0
        self.drag_idx = -1
        self.hover_idx = -1

    def duty_to_rpm(self, d: int) -> int:
        if self.is_pump:
            return int(round(1600 + ((d - 15) / 85.0) * (3180 - 1600)))
        span = max(200, self.max_rpm - self.min_rpm)
        return int(round(self.min_rpm + ((d - 15) / 85.0) * span))

    def _plot_rect(self):
        return (58, 18, max(80, self.width() - 80), max(80, self.height() - 48))

    def _to_px(self, t: float, d: int) -> QPointF:
        x0, y0, pw, ph = self._plot_rect()
        tx = max(0.0, min(1.0, (t - 25.0) / 70.0))
        ty = max(0.0, min(1.0, (d - 15.0) / 85.0))
        return QPointF(x0 + tx * pw, y0 + ph - ty * ph)

    def _from_px(self, pos: QPointF):
        x0, y0, pw, ph = self._plot_rect()
        tx = max(0.0, min(1.0, (pos.x() - x0) / pw))
        ty = max(0.0, min(1.0, (y0 + ph - pos.y()) / ph))
        return round(25.0 + tx * 70.0, 1), max(15, min(100, int(round(15.0 + ty * 85.0))))

    def set_data(self, temps, duties, is_pump=False, min_rpm=380, max_rpm=2100):
        self.temps = list((float(x) for x in temps))
        self.duties = list((int(x) for x in duties))
        self.is_pump = bool(is_pump)
        self.min_rpm = int(min_rpm or 380)
        self.max_rpm = int(max_rpm or 2100)
        self.update()

    def set_live(self, temp_c: float, rpm: int):
        self.live_temp = float(temp_c or 0.0)
        self.live_rpm = int(rpm or 0)
        self.update()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and len(self.temps) < 8:
            t, d = self._from_px(ev.position())
            self.pointAdded.emit(t, d)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            best_i, best_dist = -1, 18.0
            for i, (t, d) in enumerate(zip(self.temps, self.duties)):
                pt = self._to_px(t, d)
                dist = ((pt.x() - ev.position().x()) ** 2 + (pt.y() - ev.position().y()) ** 2) ** 0.5
                if dist < best_dist:
                    best_i, best_dist = i, dist
            self.drag_idx = best_i
            self.update()

    def mouseMoveEvent(self, ev):
        if self.drag_idx >= 0:
            t, d = self._from_px(ev.position())
            lo = 25.0 if self.drag_idx == 0 else self.temps[self.drag_idx - 1] + 2.0
            hi = 95.0 if self.drag_idx == len(self.temps) - 1 else self.temps[self.drag_idx + 1] - 2.0
            t = max(lo, min(hi, t))
            self.temps[self.drag_idx] = t
            self.duties[self.drag_idx] = d
            self.pointDragged.emit(self.drag_idx, t, d)
            self.update()
        else:
            best_i, best_dist = -1, 16.0
            for i, (t, d) in enumerate(zip(self.temps, self.duties)):
                pt = self._to_px(t, d)
                dist = ((pt.x() - ev.position().x()) ** 2 + (pt.y() - ev.position().y()) ** 2) ** 0.5
                if dist < best_dist:
                    best_i, best_dist = i, dist
            if best_i != self.hover_idx:
                self.hover_idx = best_i
                self.setCursor(Qt.CursorShape.PointingHandCursor if best_i >= 0 else Qt.CursorShape.ArrowCursor)
                self.update()

    def mouseReleaseEvent(self, ev):
        if self.drag_idx >= 0:
            self.drag_idx = -1
            self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x0, y0, pw, ph = self._plot_rect()
        p.fillRect(self.rect(), QColor("#0b1120"))
        p.setPen(QPen(QColor("#1e293b"), 1))
        p.drawRoundedRect(x0, y0, pw, ph, 6, 6)
        p.setFont(QFont("Sans", 8))
        for pct in (20, 40, 60, 80, 100):
            pt = self._to_px(25.0, pct)
            p.setPen(QPen(QColor("#1e293b"), 1, Qt.PenStyle.DashLine))
            p.drawLine(int(x0), int(pt.y()), int(x0 + pw), int(pt.y()))
            p.setPen(QColor("#94a3b8"))
            p.drawText(4, int(pt.y()) + 4, f"{self.duty_to_rpm(pct)}")
        for tc in (30, 40, 50, 60, 70, 80, 90):
            pt = self._to_px(float(tc), 15)
            p.setPen(QPen(QColor("#1e293b"), 1, Qt.PenStyle.DashLine))
            p.drawLine(int(pt.x()), int(y0), int(pt.x()), int(y0 + ph))
            p.setPen(QColor("#94a3b8"))
            p.drawText(int(pt.x()) - 14, int(y0 + ph + 16), f"{tc}°C")
        p.setPen(QColor("#38bdf8"))
        p.drawText(6, 13, "RPM")
        pts = list((self._to_px(t, d) for t, d in zip(self.temps, self.duties)))
        if len(pts) >= 2:
            fp = QPainterPath()
            fp.moveTo(pts[0].x(), y0 + ph)
            for pt in pts:
                fp.lineTo(pt.x(), pt.y())
            fp.lineTo(pts[-1].x(), y0 + ph)
            fp.closeSubpath()
            acc = QColor("#a855f7") if self.is_pump else QColor("#0ea5e9")
            af = QColor(acc)
            af.setAlpha(45)
            p.fillPath(fp, af)
            lp = QPainterPath()
            lp.moveTo(pts[0])
            for pt in pts[1:]:
                lp.lineTo(pt)
            p.setPen(QPen(acc, 2.5))
            p.drawPath(lp)
        if self.live_temp > 0:
            lt = max(25.0, min(95.0, self.live_temp))
            ld = self.duties[-1]
            if lt <= self.temps[0]:
                ld = self.duties[0]
            else:
                for k in range(len(self.temps) - 1):
                    if self.temps[k] <= lt <= self.temps[k + 1]:
                        span = max(0.1, self.temps[k + 1] - self.temps[k])
                        ld = int(round(self.duties[k] + ((lt - self.temps[k]) / span) * (self.duties[k + 1] - self.duties[k])))
                        break
            lpt = self._to_px(lt, ld)
            p.setPen(QPen(QColor("#22c55e"), 1.2, Qt.PenStyle.DotLine))
            p.drawLine(int(lpt.x()), int(y0), int(lpt.x()), int(y0 + ph))
            p.setBrush(QBrush(QColor("#22c55e")))
            p.setPen(QPen(QColor("#ffffff"), 1.5))
            p.drawEllipse(lpt, 5, 5)
            txt = f"Now: {self.live_temp:.0f}°C -> {self.duty_to_rpm(ld)} RPM ({ld}%)"
            if self.live_rpm > 0:
                txt += f" | Live: {self.live_rpm} RPM"
            p.setPen(QColor("#4ade80"))
            p.drawText(int(x0 + 8), int(y0 + 15), txt)
        for i, (pt, t, d) in enumerate(zip(pts, self.temps, self.duties)):
            act = (i == self.drag_idx or i == self.hover_idx)
            p.setBrush(QBrush(QColor("#facc15") if act else QColor("#38bdf8")))
            p.setPen(QPen(QColor("#ffffff"), 1.8))
            p.drawEllipse(pt, 7.5 if act else 5.5, 7.5 if act else 5.5)
            if act:
                p.setPen(QColor("#f8fafc"))
                p.drawText(int(pt.x()) - 34, int(pt.y()) - 11, f"{t:.0f}°C / {self.duty_to_rpm(d)} RPM")
        p.end()
