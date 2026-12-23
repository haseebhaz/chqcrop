"""Turns chequecrop.svg into chequecrop.ico with every size Windows asks for.
Run from this folder:  python make_icon.py"""
import io
import re

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

full = open("chequecrop.svg", encoding="utf-8").read()
# Tiny sizes: leave out the lines of writing, which would only blur
tiny = re.sub(r'<rect x="38"[^>]*/>', "", full)


def render(size):
    im = QImage(size, size, QImage.Format.Format_ARGB32)
    im.fill(Qt.GlobalColor.transparent)
    p = QPainter(im)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray((tiny if size <= 24 else full).encode())).render(p)
    p.end()
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    im.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


sizes = [256, 128, 64, 48, 40, 32, 24, 20, 16]
images = [render(s) for s in sizes]
images[0].save("chequecrop.ico", sizes=[(s, s) for s in sizes], append_images=images[1:])
