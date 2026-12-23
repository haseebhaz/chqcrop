"""The look of HazCheques: colours, painted controls and the scanner picture.

Everything is drawn by the app itself (Qt's painter), so it looks the same on
every Windows PC and needs no graphics card, web browser or internet.
"""
import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QWidget

NAVY = QColor("#171C38")
PLUM = QColor("#453B5E")
DUSK = QColor("#565A8E")
MIST = QColor("#F3F1FC")      # top of the pale sheet
LAVENDER = QColor("#DCD9F3")  # bottom of the pale sheet
GLOW = QColor("#9AD6FF")
LAMP = QColor("#FFD27A")      # only for "needs your attention"
INK = QColor("#20233F")
INK_SOFT = QColor("#555975")
WHITE = QColor("#FFFFFF")
# One font family per weight: Windows treats these the same way on every PC
FAMILIES = {QFont.Weight.Normal: "ChequeCrop Figtree Regular",
            QFont.Weight.Medium: "ChequeCrop Figtree Medium",
            QFont.Weight.DemiBold: "ChequeCrop Figtree SemiBold"}


def alpha(color, a):
    c = QColor(color)
    c.setAlpha(a)
    return c


def font(px, weight=QFont.Weight.Normal):
    f = QFont(FAMILIES[weight])
    f.setPixelSize(px)
    return f


def rounded(rect, r):
    p = QPainterPath()
    p.addRoundedRect(QRectF(rect), r, r)
    return p


def blurred(image, factor):
    """Cheap soft blur: shrink the picture, then stretch it back."""
    w, h = image.width(), image.height()
    ratio = image.devicePixelRatio()
    steps = max(1, int(math.log2(factor)))
    im = image
    smooth = Qt.TransformationMode.SmoothTransformation
    ignore = Qt.AspectRatioMode.IgnoreAspectRatio
    for _ in range(steps):
        im = im.scaled(max(1, im.width() // 2), max(1, im.height() // 2), ignore, smooth)
    for _ in range(steps):
        im = im.scaled(im.width() * 2, im.height() * 2, ignore, smooth)
    im = im.scaled(w, h, ignore, smooth)
    im.setDevicePixelRatio(ratio)
    return im


def paint_backdrop(p, rect):
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    g.setColorAt(0, NAVY)
    g.setColorAt(0.5, PLUM)
    g.setColorAt(1, DUSK)
    p.fillRect(rect, g)
    r = QRadialGradient(QPointF(rect.width() * 0.05, rect.height() * 0.35), rect.width() * 0.55)
    r.setColorAt(0, QColor(58, 104, 158, 120))
    r.setColorAt(1, QColor(58, 104, 158, 0))
    p.fillRect(rect, r)


# ------------------------------------------------------------------ icons
def icon_path(name):
    """Line icons on a 24 x 24 grid."""
    p = QPainterPath()
    if name == "folder":
        p.moveTo(3.5, 18.5); p.lineTo(3.5, 6); p.lineTo(9.5, 6); p.lineTo(11.5, 8.5)
        p.lineTo(20.5, 8.5); p.lineTo(20.5, 18.5); p.closeSubpath()
    elif name == "scan":
        for x, y, dx, dy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1)):
            p.moveTo(x + 4 * dx, y); p.lineTo(x, y); p.lineTo(x, y + 4 * dy)
        p.moveTo(3, 12); p.lineTo(21, 12)
    elif name == "plus":
        p.moveTo(12, 6); p.lineTo(12, 18); p.moveTo(6, 12); p.lineTo(18, 12)
    elif name == "minus":
        p.moveTo(6, 12); p.lineTo(18, 12)
    elif name == "close":
        p.moveTo(7, 7); p.lineTo(17, 17); p.moveTo(17, 7); p.lineTo(7, 17)
    elif name == "open":
        p.moveTo(8, 16); p.lineTo(16.5, 7.5); p.moveTo(9.5, 7.5); p.lineTo(16.5, 7.5)
        p.lineTo(16.5, 14.5)
    elif name == "alert":
        p.moveTo(12, 6); p.lineTo(12, 13.5); p.moveTo(12, 17.4); p.lineTo(12, 17.6)
    return p


def draw_icon(p, name, rect, color, width=1.7):
    p.save()
    p.translate(rect.center().x() - rect.width() / 2, rect.center().y() - rect.height() / 2)
    s = rect.width() / 24
    p.scale(s, s)
    pen = QPen(color, width / s)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(icon_path(name))
    p.restore()


# --------------------------------------------------------------- controls
class PillButton(QAbstractButton):
    """kind: 'glow' (main action), 'dark', or 'quiet' (on the pale sheet)."""

    def __init__(self, text, kind="quiet", icon=None, height=40, parent=None):
        super().__init__(parent)
        self.setText(text)
        self.kind, self.icon_name, self.h = kind, icon, height
        self.setFont(font(17 if kind == "glow" else 14, QFont.Weight.DemiBold))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def sizeHint(self):
        w = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        return QSize(int(w + self.h * 0.9 + (30 if self.icon_name else 0)) + 6, self.h + 6)

    minimumSizeHint = sizeHint

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        radius = r.height() / 2
        hot = self.underMouse() and self.isEnabled()
        if not self.isEnabled():
            p.setOpacity(0.45)
        if self.kind == "glow":
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#FFFFFF" if hot else "#EAF5FF"))
            g.setColorAt(1, QColor("#C7DEFF" if hot else "#B4CEFA"))
            fg = INK
        elif self.kind == "dark":
            g, fg = QColor("#3A3F6E" if hot else "#2A2E54"), WHITE
        else:
            g, fg = QColor(255, 255, 255, 235 if hot else 165), INK
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, radius, radius)
        if self.isDown():
            p.setBrush(QColor(20, 24, 60, 30))
            p.drawRoundedRect(r, radius, radius)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(GLOW if self.kind == "glow" else QColor("#4C6FD0"), 2))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), radius + 2, radius + 2)
        p.setFont(self.font())
        tw = QFontMetricsF(self.font()).horizontalAdvance(self.text())
        x = r.center().x() - (tw + (30 if self.icon_name else 0)) / 2
        if self.icon_name:
            draw_icon(p, self.icon_name, QRectF(x, r.center().y() - 11, 22, 22), fg, 1.9)
            x += 30
        p.setPen(fg)
        p.drawText(QRectF(x, r.top(), tw + 4, r.height()), Qt.AlignmentFlag.AlignVCenter, self.text())


class RoundButton(QAbstractButton):
    def __init__(self, icon, tip, size=34, parent=None):
        super().__init__(parent)
        self.icon_name = icon
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(QPen(QColor("#4C6FD0"), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 245 if self.underMouse() else 175))
        p.drawEllipse(r)
        s = self.width() * 0.62
        draw_icon(p, self.icon_name, QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), INK)


class Toggle(QCheckBox):
    """The pill switch from the sample."""

    def __init__(self, name, parent=None):
        super().__init__(parent)
        self.setAccessibleName(name)
        self.setFixedSize(56, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(3, 4, 50, 26)
        if self.isChecked():
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, QColor("#7FA6EE"))
            g.setColorAt(1, QColor("#3B4583"))
        else:
            g = QColor("#8D90AB")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, 13, 13)
        p.setBrush(WHITE)
        x = r.right() - 23 if self.isChecked() else r.left() + 3
        p.drawEllipse(QRectF(x, r.top() + 3, 20, 20))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#4C6FD0"), 2))
            p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 15, 15)


# ----------------------------------------------------------- scanner scene
class Scene(QWidget):
    """The glowing scanner. Shows the real page being worked on, with every
    cheque that was found lifted off the paper."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.page = None        # QPixmap of the scan
        self.boxes = []         # cheque boxes as fractions of the page
        self.lift = 0.0
        self.sweep = 0.42       # position of the light bar, 0..1
        self.marked = set()     # cheques that need attention
        self._base = None
        self._lift = QVariantAnimation(self, duration=650, startValue=0.0, endValue=1.0)
        self._lift.setEasingCurve(QEasingCurve.Type.OutBack)
        self._lift.valueChanged.connect(self._set_lift)
        self._scan = QVariantAnimation(self, duration=1500, startValue=0.02, endValue=0.98)
        self._scan.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._scan.setLoopCount(-1)
        self._scan.valueChanged.connect(self._set_sweep)

    def _set_lift(self, v):
        self.lift = v
        self.update()

    def _set_sweep(self, v):
        self.sweep = v
        self.update()

    def start(self):
        self.page, self.boxes, self.marked, self.lift = None, [], set(), 0.0
        self._scan.start()

    def show_page(self, pixmap, boxes):
        self._full, self.boxes, self.marked = pixmap, boxes, set()
        self._fit_page()
        self._lift.stop()
        self._lift.start()

    def finish(self):
        self._scan.stop()
        self.sweep = None if self.page is not None else 0.42
        self.update()

    def resizeEvent(self, _):
        self._base = None
        if self.page is not None:
            self._fit_page()

    def _fit_page(self):
        """Shrink the scan smoothly to about its size on screen, so print stays clean."""
        s = min(self.width() / 1.80, self.height() / 1.30)
        height = max(200, int(s * self.devicePixelRatioF()))
        self.page = self._full
        if height < self._full.height():
            self.page = self._full.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)

    # The plane: u runs to the lower right, v to the lower left, both 0..1
    def _plane(self, z=0.0):
        s = min(self.width() / 1.80, self.height() / 1.30)
        ox, oy = self.width() / 2, self.height() * 0.5 - s * 0.55
        return QTransform(s * 0.866, s * 0.5, -s * 0.866, s * 0.5, ox, oy - z * s)

    @staticmethod
    def _page_rect(aspect):
        h = 0.86
        w = min(0.80, h * aspect)
        return QRectF(0.5 - w / 2, 0.5 - h / 2, w, h)

    def _paint_base(self):
        ratio = self.devicePixelRatioF()
        im = QImage(self.size() * ratio, QImage.Format.Format_ARGB32_Premultiplied)
        im.setDevicePixelRatio(ratio)
        im.fill(Qt.GlobalColor.transparent)
        slab = rounded(QRectF(0, 0, 1, 1), 0.15)
        glow = im.copy()

        # light spilling from the rim, and the shadow under the slab
        p = QPainter(glow)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 14, 34, 170))
        p.drawPath(self._plane(-0.24).map(slab))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(alpha(GLOW, 230), 16))
        p.drawPath(self._plane().map(slab))
        p.end()
        glow = blurred(glow, 32 * ratio)
        # fade the light out before it reaches the edge of this widget
        p = QPainter(glow)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        w, h = self.width(), self.height()
        for x, y, size in ((w, 0, w), (0, h, h)):
            fade = QLinearGradient(0, 0, x, y)
            edge = min(0.45, 56 / size)
            for at, a in ((0, 0), (edge, 255), (1 - edge, 255), (1, 0)):
                fade.setColorAt(at, QColor(0, 0, 0, a))
            p.fillRect(self.rect(), fade)
        p.end()

        p = QPainter(im)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawImage(0, 0, glow)
        # slab side: the same outline stacked downwards
        c = self._plane().map(QPointF(0.5, 0.5))
        half = self._plane().map(QPointF(1, 0)).x() - c.x()
        side = QLinearGradient(c.x() - half, 0, c.x() + half, 0)
        side.setColorAt(0, QColor("#B9C6F2"))
        side.setColorAt(0.42, QColor("#EFE6EE"))
        side.setColorAt(0.58, QColor("#D8C5D3"))
        side.setColorAt(1, QColor("#7E74A6"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(side)
        body = QPainterPath()
        steps = 44
        for i in range(steps, -1, -1):
            body = self._plane(-0.17 * i / steps).map(slab)
            p.drawPath(body)
        # glass top
        top = self._plane().map(slab)
        r = top.boundingRect()
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#2C4A78"))
        g.setColorAt(0.55, QColor("#262C54"))
        g.setColorAt(1, QColor("#3E3560"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#E6F5FF"), 4))
        p.drawPath(top)
        p.end()
        self._base = QPixmap.fromImage(im)

    def _paint_sheet(self, p, rect, m):
        path = QPainterPath()
        path.addRect(rect)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 12, 32, 110))
        p.drawPath(self._plane(-0.012).map(path))
        p.setBrush(QColor("#F4F2FB"))
        p.drawPath(m.map(path))

    def paintEvent(self, _):
        if self._base is None:
            self._paint_base()
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(0, 0, self._base)
        m = self._plane(0.012)
        aspect = self.page.width() / self.page.height() if self.page is not None else 0.707
        rect = self._page_rect(aspect)
        self._paint_sheet(p, rect, m)
        if self.page is not None:
            self._paint_page(p, rect, m)
        else:
            self._paint_blank(p, rect, m)
        if self.sweep is not None:
            self._paint_bar(p)

    def _paint_blank(self, p, rect, m):
        """Empty state: a sheet with three drawn cheques."""
        for i in range(3):
            y = rect.top() + rect.height() * (0.05 + i * 0.31)
            box = QRectF(rect.left() + 0.03, y, rect.width() - 0.06, rect.height() * 0.27)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#D9DDF6"))
            p.drawPath(m.map(rounded(box, 0.012)))
            pen = QPen(QColor("#8F97C9"), 2.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            for fx, fy, fw in ((.06, .22, .3), (.06, .45, .62), (.06, .62, .45), (.06, .85, .75)):
                a = QPointF(box.left() + fx * box.width(), box.top() + fy * box.height())
                p.drawLine(m.map(a), m.map(a + QPointF(fw * box.width(), 0)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#A9B1E0"))
            p.drawPath(m.map(rounded(QRectF(box.right() - .19 * box.width(), box.top() + .38 * box.height(),
                                            .14 * box.width(), .2 * box.height()), 0.006)))

    def _paint_page(self, p, rect, m):
        pw, ph = self.page.width(), self.page.height()
        to_page = QTransform().translate(rect.left(), rect.top()).scale(rect.width() / pw, rect.height() / ph)
        p.setTransform(to_page * m, True)
        p.drawPixmap(0, 0, self.page)
        p.resetTransform()
        z = 0.012 + 0.075 * self.lift
        up = self._plane(z)
        for i, (x0, y0, x1, y1) in enumerate(self.boxes):
            src = QRectF(x0 * pw, y0 * ph, (x1 - x0) * pw, (y1 - y0) * ph)
            box = QRectF(rect.left() + x0 * rect.width(), rect.top() + y0 * rect.height(),
                         (x1 - x0) * rect.width(), (y1 - y0) * rect.height())
            outline = QPainterPath()
            outline.addRect(box)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(30, 34, 80, int(90 * min(1, max(0, self.lift)))))
            p.drawPath(m.map(outline))
            p.setTransform(to_page * up, True)
            p.drawPixmap(src, self.page, src)
            p.resetTransform()
            color = LAMP if i in self.marked else GLOW
            strength = min(1, max(0, self.lift))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for width, a in ((9, 45), (5, 90), (2, 255)):
                p.setPen(QPen(alpha(color, int(a * strength)), width))
                p.drawPath(up.map(outline))

    def _paint_bar(self, p):
        """The scanner's light bar."""
        z = self._plane(0.05)
        v = 0.03 + 0.94 * self.sweep
        a, b = z.map(QPointF(0.05, v)), z.map(QPointF(0.95, v))
        flat = self._plane(0.013)
        far = max(0.07, v - 0.16)
        fan = QPainterPath(z.map(QPointF(0.2, v)))
        for q in (z.map(QPointF(0.8, v)), flat.map(QPointF(0.8, far)), flat.map(QPointF(0.2, far))):
            fan.lineTo(q)
        fan.closeSubpath()
        g = QLinearGradient(z.map(QPointF(0.2, v)), flat.map(QPointF(0.2, far)))
        g.setColorAt(0, alpha(GLOW, 150))
        g.setColorAt(1, alpha(GLOW, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawPath(fan)
        for width, color in ((18, alpha(GLOW, 40)), (10, alpha(GLOW, 90)), (4, QColor("#F2FAFF"))):
            pen = QPen(color, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(a, b)
