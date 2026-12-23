"""ChequeCrop - Windows desktop app.

Pick a scanned page (JPG/PNG/PDF) with 1-4 cheques. The app crops every
cheque into its own JPG named after the cheque number (read from the MICR
line) and keeps each file under the size limit (30 KB by default).
Everything is processed offline on this PC.
"""
import os
import sys
import threading

from PIL import Image

import chqcore

APP_NAME = "ChequeCrop"
CREDIT = "Developed By : Haseeb Kakkodi {Flavia}"
SCAN_TYPES = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".pdf")

if len(sys.argv) > 1 and sys.argv[1] != "--check-window":
    # Command-line mode for batch use:  ChequeCrop.exe scan.jpg [output_folder]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(os.path.abspath(sys.argv[1])), "Cheques")
    chqcore.process_file(sys.argv[1], out)
    sys.exit(0)

from PySide6.QtCore import QRectF, Qt, QThread, QTimer, QUrl, Signal  # noqa: E402
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QFontMetricsF,  # noqa: E402
                           QIcon, QImage, QLinearGradient, QPainter, QPixmap)
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,  # noqa: E402
                               QLineEdit, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import look  # noqa: E402
from look import PillButton, RoundButton, Scene, Toggle, font  # noqa: E402

W = QFont.Weight


def to_pixmap(bgr):
    h, w = bgr.shape[:2]
    return QPixmap.fromImage(QImage(bgr.tobytes(), w, h, w * 3, QImage.Format.Format_BGR888))


def label(text, px, color, weight=W.Normal, wrap=False):
    lb = QLabel(text)
    lb.setTextFormat(Qt.TextFormat.PlainText)
    lb.setFont(font(px, weight))
    lb.setStyleSheet(f"color: {color.name()};")
    lb.setWordWrap(wrap)
    return lb


class Worker(QThread):
    """Does the cropping in the background so the window never freezes."""
    file_started = Signal(str, str)
    page_found = Signal(object, object)
    cheque_saved = Signal(dict)
    number_needed = Signal(object, str)
    problem = Signal(str, str)

    def __init__(self, files, out_dir, max_bytes, parent):
        super().__init__(parent)
        self.files, self.out_dir, self.max_bytes = files, out_dir, max_bytes
        self._answered = threading.Event()
        self._answer = None
        self.cancelled = False

    def answer(self, text):
        self._answer = text
        self._answered.set()

    def _ask(self, cheque, guess):
        if self.cancelled:
            return None
        self._answered.clear()
        self.number_needed.emit(cheque, guess)
        self._answered.wait()
        return self._answer

    def run(self):
        for f in self.files:
            if self.cancelled:
                return
            out = self.out_dir or os.path.join(os.path.dirname(f), "Cheques")
            name = os.path.basename(f)
            self.file_started.emit(name, out)
            found = []

            def on_page(page, boxes):
                found.extend(boxes)
                self.page_found.emit(page, boxes)

            try:
                chqcore.process_file(f, out, self.max_bytes, ask_name=self._ask, log=lambda _: None,
                                     on_page=on_page, on_saved=self.cheque_saved.emit)
                if not found:
                    self.problem.emit(name, "No cheques found. Check that the scan is in colour and upright.")
            except Exception as e:
                self.problem.emit(name, f"Could not finish this file: {e}")


class Row(QWidget):
    """One saved cheque: picture, number and how much of the size limit it uses."""

    def __init__(self, info, limit):
        super().__init__()
        self.path = info["path"]
        self.bytes, self.limit, self.source = info["bytes"], limit, info["source"]
        self.name = os.path.splitext(os.path.basename(self.path))[0]
        self.pix = QPixmap()
        self.pix.loadFromData(info["jpeg"])
        self.setFixedHeight(84)
        self.setAccessibleName(f"Cheque {self.name}")
        self.open_btn = RoundButton("open", f"Open cheque {self.name}", 36, self)
        self.open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.path)))

    def resizeEvent(self, _):
        self.open_btn.move(self.width() - 40, 22)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        th = 64
        tw = min(150, th * self.pix.width() / max(1, self.pix.height()))
        th = tw * self.pix.height() / max(1, self.pix.width())
        pic = QRectF(0, 8 + (64 - th) / 2, tw, th)
        p.setClipPath(look.rounded(pic, 7))
        ratio = self.devicePixelRatioF()
        small = self.pix.scaled(int(tw * ratio), int(th * ratio), Qt.AspectRatioMode.IgnoreAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap(pic, small, QRectF(small.rect()))
        p.setClipping(False)

        x, right = 168, self.width() - 56
        p.setFont(font(22, W.DemiBold))
        p.setPen(look.INK)
        name = p.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideRight, int(right - x))
        p.drawText(QRectF(x, 10, right - x, 28), Qt.AlignmentFlag.AlignVCenter, name)
        note = {"typed": "typed by you", "unnamed": "no number given"}.get(self.source)
        if note:
            nx = x + QFontMetricsF(font(22, W.DemiBold)).horizontalAdvance(name) + 10
            p.setFont(font(12, W.DemiBold))
            nw = QFontMetricsF(p.font()).horizontalAdvance(note) + 18
            if nx + nw <= right:
                chip = QRectF(nx, 14, nw, 21)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(look.LAMP)
                p.drawRoundedRect(chip, 10.5, 10.5)
                p.setPen(look.INK)
                p.drawText(chip, Qt.AlignmentFlag.AlignCenter, note)
                note = None
        p.setFont(font(13, W.Medium))
        p.setPen(look.INK_SOFT)
        over = self.bytes > self.limit
        size = f"{self.bytes / 1000:.1f} KB" + (" (over the limit)" if over else f" of {self.limit // 1000} KB")
        if note:  # no room for the tag beside the number
            size = f"{self.bytes / 1000:.1f} KB, {note}"
        p.drawText(QRectF(x, 38, right - x, 18), Qt.AlignmentFlag.AlignVCenter, size)
        bar = QRectF(x, 62, right - x, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#C3C2E0"))
        p.drawRoundedRect(bar, 2.5, 2.5)
        fill = QRectF(bar)
        fill.setWidth(max(5, bar.width() * min(1, self.bytes / self.limit)))
        g = QLinearGradient(bar.topLeft(), bar.topRight())
        g.setColorAt(0, QColor("#6FA8E8"))
        g.setColorAt(1, QColor("#4B4F95"))
        p.setBrush(QColor("#B3402E") if over else g)
        p.drawRoundedRect(fill, 2.5, 2.5)


class Problem(QWidget):
    def __init__(self, name, text):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 8)
        lay.setSpacing(14)
        badge = QLabel()
        pm = QPixmap(72, 72)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(look.LAMP)
        p.drawEllipse(QRectF(0, 0, 36, 36))
        look.draw_icon(p, "alert", QRectF(6, 6, 24, 24), look.INK, 2.4)
        p.end()
        badge.setPixmap(pm)
        lay.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(name, 15, look.INK, W.DemiBold, wrap=True))
        col.addWidget(label(text, 14, look.INK_SOFT, wrap=True))
        lay.addLayout(col, 1)


class PathLabel(QLabel):
    """Keeps the end of a long folder path visible."""

    def set_path(self, text):
        self.full = text
        self.setToolTip(text)
        self._fit()

    def _fit(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideMiddle, self.width()))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()


class Sheet(QWidget):
    """The pale panel on the right."""
    RADIUS = 30

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        g = QLinearGradient(r.topRight(), r.bottomLeft())
        g.setColorAt(0, look.MIST)
        g.setColorAt(0.6, look.LAVENDER)
        g.setColorAt(1, QColor("#BFD3F7"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, self.RADIUS, self.RADIUS)


class NumberPrompt(QWidget):
    """Covers the window, shows the cheque and asks for its number."""
    done = Signal(str)

    def __init__(self, parent, cheque, guess):
        ratio = parent.devicePixelRatioF()
        behind = parent.grab().toImage()  # before this widget joins the window
        super().__init__(parent)
        self.back = look.blurred(behind, 16 * ratio)
        self.card = Sheet(self)
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(34, 28, 34, 28)
        lay.setSpacing(6)
        lay.addWidget(label("Type this cheque's number", 24, look.INK, W.DemiBold))
        lay.addWidget(label("It could not be read from the scan. "
                            "It is the first 6 digits of the line at the bottom.", 14, look.INK_SOFT, wrap=True))
        lay.addSpacing(8)
        pix = to_pixmap(cheque)
        pw = min(620, parent.width() - 140)
        ph = min(290, parent.height() - 290)
        pix = pix.scaled(int(pw * ratio), int(ph * ratio), Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        pix.setDevicePixelRatio(ratio)
        pic = QLabel()
        pic.setPixmap(pix)
        lay.addWidget(pic, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.entry = QLineEdit(guess or "")
        self.entry.setAccessibleName("Cheque number")
        self.entry.setFont(font(24, W.DemiBold))
        self.entry.setFixedSize(210, 50)
        self.entry.setStyleSheet("QLineEdit { background: white; color: #20233F; border: 2px solid #6C7FD0;"
                                 " border-radius: 16px; padding: 0 14px; selection-background-color: #4B4F95; }")
        self.entry.selectAll()
        skip = PillButton("Skip", "quiet", height=44)
        skip.setToolTip("Save it as page and cheque position instead of a number")
        self.save = PillButton("Save number", "dark", height=44)
        self.save.setEnabled(bool(guess))
        self.entry.textChanged.connect(lambda t: self.save.setEnabled(bool(t.strip())))
        self.entry.returnPressed.connect(self._accept)
        self.save.clicked.connect(self._accept)
        skip.clicked.connect(lambda: self.done.emit(""))
        row.addWidget(self.entry)
        row.addStretch(1)
        row.addWidget(skip)
        row.addWidget(self.save)
        lay.addLayout(row)
        self.card.setFixedWidth(max(560, int(pix.width() / ratio)) + 68)
        self.setGeometry(parent.rect())
        self._centre()
        self.show()
        self.entry.setFocus()

    def _accept(self):
        if self.entry.text().strip():
            self.done.emit(self.entry.text().strip())

    def _centre(self):
        self.card.adjustSize()
        self.card.move((self.width() - self.card.width()) // 2, (self.height() - self.card.height()) // 2)

    def resizeEvent(self, _):
        self._centre()

    def focusNextPrevChild(self, forward):
        # keep the Tab key inside the prompt
        order = [self.entry] + self.card.findChildren(PillButton)
        order = [w for w in order if w.isEnabled()]
        now = order.index(self.focusWidget()) if self.focusWidget() in order else 0
        order[(now + (1 if forward else -1)) % len(order)].setFocus(Qt.FocusReason.TabFocusReason)
        return True

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawImage(self.rect(), self.back)
        p.fillRect(self.rect(), QColor(16, 18, 42, 130))


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setAcceptDrops(True)
        self.setMinimumSize(920, 560)
        self.resize(1120, 700)
        self.out_dir = ""
        self.last_out = ""
        self.worker = None
        self.prompt = None
        self.saved = 0
        self._backdrop = None

        root = QHBoxLayout(self)
        root.setContentsMargins(34, 22, 22, 22)
        root.setSpacing(26)
        root.addLayout(self._build_stage(), 52)
        root.addWidget(self._build_sheet(), 48)
        self._idle()
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()

    # ---------------------------------------------------------- building
    def _build_stage(self):
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addSpacing(6)
        self.headline = label("", 38, look.WHITE, W.Medium)
        self.detail = label("", 15, QColor("#D5D6EE"), wrap=True)
        self.detail.setFixedHeight(42)
        self.detail.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scene = Scene()
        self.scene.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.select = PillButton("Select scans", "glow", "scan", height=54)
        self.select.clicked.connect(self.pick_files)
        col.addWidget(self.headline)
        col.addSpacing(4)
        col.addWidget(self.detail)
        col.addWidget(self.scene, 1)
        col.addSpacing(6)
        col.addWidget(self.select, 0, Qt.AlignmentFlag.AlignHCenter)
        col.addSpacing(14)
        col.addWidget(label(CREDIT, 13, QColor("#E4E4F6")))
        return col

    def _build_sheet(self):
        sheet = Sheet()
        col = QVBoxLayout(sheet)
        col.setContentsMargins(28, 24, 22, 20)
        col.setSpacing(0)
        head = QHBoxLayout()
        head.addWidget(label("Saved cheques", 20, look.INK, W.DemiBold))
        head.addStretch(1)
        self.open_folder = PillButton("Open folder", "quiet", "folder", height=36)
        self.open_folder.clicked.connect(self.open_out)
        head.addWidget(self.open_folder)
        col.addLayout(head)
        col.addSpacing(8)

        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget > QWidget#list { background: transparent; }"
            "QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }"
            "QScrollBar::handle:vertical { background: #9C9FC6; border-radius: 4px; min-height: 40px; margin: 0 1px; }"
            "QScrollBar::add-line, QScrollBar::sub-line { height: 0; }"
            "QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }")
        self.area.viewport().setAutoFillBackground(False)
        holder = QWidget(objectName="list")
        self.rows = QVBoxLayout(holder)
        self.rows.setContentsMargins(0, 0, 6, 0)
        self.rows.setSpacing(2)
        self.empty = label("Each cheque appears here with its number and file size.", 15, look.INK_SOFT, wrap=True)
        self.rows.addWidget(self.empty)
        self.rows.addStretch(1)
        self.area.setWidget(holder)
        col.addWidget(self.area, 1)

        col.addSpacing(10)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #A9ABCF;")
        col.addWidget(line)
        col.addSpacing(10)
        col.addLayout(self._build_settings())
        return sheet

    def _build_settings(self):
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        grid.addWidget(label("Save to", 15, look.INK, W.DemiBold), 0, 0)
        self.where = PathLabel()
        self.where.setFont(font(14))
        self.where.setStyleSheet(f"color: {look.INK_SOFT.name()};")
        self.where.setMinimumWidth(60)
        self.where.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        grid.addWidget(self.where, 0, 1)
        change = PillButton("Change", "quiet", height=32)
        change.clicked.connect(self.pick_out)
        self.reset = RoundButton("close", "Save next to each scan again", 32)
        self.reset.clicked.connect(lambda: self.set_out(""))
        box = QHBoxLayout()
        box.setSpacing(6)
        box.addWidget(self.reset)
        box.addWidget(change)
        grid.addLayout(box, 0, 2, Qt.AlignmentFlag.AlignRight)

        grid.addWidget(label("Largest file size", 15, look.INK, W.DemiBold), 1, 0, 1, 2)
        self.max_kb = QSpinBox()
        self.max_kb.setAccessibleName("Largest file size in KB")
        self.max_kb.setRange(10, 500)
        self.max_kb.setValue(30)
        self.max_kb.setSuffix(" KB")
        self.max_kb.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.max_kb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.max_kb.setFont(font(16, W.DemiBold))
        self.max_kb.setFixedSize(82, 32)
        self.max_kb.setStyleSheet("QSpinBox { background: transparent; color: #20233F; border: 0; border-radius: 10px;"
                                  " selection-background-color: #4B4F95; } QSpinBox:focus { background: white; }")
        less, more = RoundButton("minus", "Smaller files", 34), RoundButton("plus", "Larger files", 34)
        less.clicked.connect(self.max_kb.stepDown)
        more.clicked.connect(self.max_kb.stepUp)
        for b in (less, more):
            b.setAutoRepeat(True)
        box = QHBoxLayout()
        box.setSpacing(2)
        for w in (less, self.max_kb, more):
            box.addWidget(w)
        grid.addLayout(box, 1, 2, Qt.AlignmentFlag.AlignRight)

        grid.addWidget(label("Open the folder when finished", 15, look.INK, W.DemiBold), 2, 0, 1, 2)
        self.auto_open = Toggle("Open the folder when finished")
        grid.addWidget(self.auto_open, 2, 2, Qt.AlignmentFlag.AlignRight)
        self.set_out("")
        return grid

    # ---------------------------------------------------------- painting
    def paintEvent(self, _):
        ratio = self.devicePixelRatioF()
        if self._backdrop is None or self._backdrop.size() != self.size() * ratio:
            self._backdrop = QPixmap(self.size() * ratio)
            self._backdrop.setDevicePixelRatio(ratio)
            p = QPainter(self._backdrop)
            look.paint_backdrop(p, QRectF(self.rect()))
            p.end()
        QPainter(self).drawPixmap(0, 0, self._backdrop)

    def resizeEvent(self, _):
        if self.prompt:
            self.prompt.setGeometry(self.rect())

    # ---------------------------------------------------------- settings
    def set_out(self, folder):
        self.out_dir = folder
        self.where.set_path(os.path.normpath(folder) if folder else "Next to each scan")
        self.reset.setVisible(bool(folder))

    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, "Choose where to save the cheques", self.out_dir)
        if d:
            self.set_out(d)

    def open_out(self):
        d = self.last_out or self.out_dir
        if d and os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    # -------------------------------------------------------------- work
    def _idle(self):
        self.headline.setText("Ready for your scans")
        self.detail.setText("Select a scanned page, or drop it here. JPG, PNG, TIF and PDF all work.")
        self.open_folder.setEnabled(False)

    def pick_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select scanned cheque pages", "",
            "Scans (*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.pdf);;All files (*.*)")
        self.run(files)

    def dragEnterEvent(self, e):
        if not self.worker and self._dropped(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.run(self._dropped(e))

    @staticmethod
    def _dropped(e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        return [f for f in paths if f.lower().endswith(SCAN_TYPES)]

    def _add_row(self, widget):
        self.empty.hide()
        self.rows.insertWidget(self.rows.count() - 1, widget)
        QTimer.singleShot(0, lambda: self.area.verticalScrollBar().setValue(
            self.area.verticalScrollBar().maximum()))

    def run(self, files):
        if not files or self.worker:
            return
        for i in range(self.rows.count() - 2, 0, -1):  # keep the empty text and the stretch
            self.rows.takeAt(i).widget().deleteLater()
        self.saved, self.problems = 0, 0
        self.select.setEnabled(False)
        self.headline.setText("Finding cheques")
        self.scene.start()
        limit = self.max_kb.value() * 1000
        self.worker = w = Worker(files, self.out_dir, limit, self)
        w.file_started.connect(self._on_file)
        w.page_found.connect(self._on_page)
        w.cheque_saved.connect(lambda info: self._on_saved(info, limit))
        w.number_needed.connect(self._on_number_needed)
        w.problem.connect(self._on_problem)
        w.finished.connect(self._on_finished)
        w.start()

    def _on_file(self, name, out):
        self.last_out = out
        self.detail.setText(name)

    def _on_page(self, page, boxes):
        h, w = page.shape[:2]
        self.scene.show_page(to_pixmap(page), [(a / w, b / h, c / w, d / h) for a, b, c, d in boxes])
        self.page_done = 0

    def _on_saved(self, info, limit):
        self.saved += 1
        self.page_done = info["index"] + 1
        self.scene.marked.discard(info["index"])
        self._add_row(Row(info, limit))

    def _on_number_needed(self, cheque, guess):
        self.scene.marked = {self.page_done}
        self.scene.update()
        self.prompt = NumberPrompt(self, cheque, guess)
        self.prompt.done.connect(self._on_number)

    def _on_number(self, text):
        self.prompt.deleteLater()
        self.prompt = None
        self.worker.answer(text)

    def _on_problem(self, name, text):
        self.problems += 1
        self._add_row(Problem(name, text))

    def _on_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.select.setEnabled(True)
        self.scene.finish()
        n = self.saved
        self.headline.setText(f"{n} cheque{'' if n == 1 else 's'} saved" if n else "No cheques saved")
        self.detail.setText("Some files need a look. See the list." if self.problems else
                            "Select more scans whenever you are ready.")
        self.open_folder.setEnabled(n > 0)
        if n and self.auto_open.isChecked():
            self.open_out()

    def closeEvent(self, e):
        if self.worker:
            self.worker.cancelled = True
            self.worker.answer(None)
            self.worker.wait()
        super().closeEvent(e)


def app_icon():
    icon = QIcon()
    with Image.open(chqcore._resource(os.path.join("icon", "chequecrop.ico"))) as ico:
        for size in sorted(ico.info["sizes"]):
            im = ico.ico.getimage(size).convert("RGBA")
            icon.addPixmap(QPixmap.fromImage(
                QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format.Format_RGBA8888)))
    return icon


def make_app():
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    for weight in ("Regular", "Medium", "SemiBold"):
        QFontDatabase.addApplicationFont(chqcore._resource(os.path.join("fonts", f"Figtree-{weight}.ttf")))
    app.setFont(font(14))
    return app


if __name__ == "__main__":
    app = make_app()
    win = Window()
    win.show()
    if len(sys.argv) > 1:  # --check-window: used by the automatic build to prove the window opens
        QTimer.singleShot(800, app.quit)
    sys.exit(app.exec())
