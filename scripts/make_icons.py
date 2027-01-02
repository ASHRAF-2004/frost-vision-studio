"""Render the brand SVGs into native installer/application icon assets."""
import os
from io import BytesIO
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PIL import Image

root = Path(__file__).resolve().parents[1]
app = QGuiApplication.instance() or QGuiApplication([])


def render(size):
    """Draw each size from vectors; tiny frames use the simplified mark."""
    name = "mark-small.svg" if size <= 32 else "mark.svg"
    canvas = QImage(size, size, QImage.Format.Format_ARGB32)
    canvas.fill(0)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(str(root / "assets/brand" / name)).render(painter)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    canvas.save(buffer, "PNG")
    return Image.open(BytesIO(bytes(buffer.data())))


frames = [render(size) for size in (256, 128, 64, 48, 40, 32, 24, 20, 16)]
frames[0].save(root / "assets/icon.png")
frames[0].save(root / "assets/icon.ico", sizes=[frame.size for frame in frames], append_images=frames[1:])
