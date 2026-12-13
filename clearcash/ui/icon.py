"""Application icon drawn in code (no binary assets required)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def make_image(size: int = 256) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0, QColor("#2F7BFF"))
    grad.setColorAt(1, QColor("#14C8C0"))
    path = QPainterPath()
    path.addRoundedRect(QRectF(size * 0.04, size * 0.04, size * 0.92, size * 0.92), size * 0.22, size * 0.22)
    p.fillPath(path, grad)
    pen = QPen(QColor("white"), size * 0.085, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    # a "C" ring with a sparkle
    p.drawArc(QRectF(size * 0.25, size * 0.25, size * 0.5, size * 0.5), 40 * 16, 280 * 16)
    c = QPointF(size * 0.74, size * 0.28)
    r = size * 0.07
    p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
    p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
    p.end()
    return img


def make_icon() -> QIcon:
    return QIcon(QPixmap.fromImage(make_image(256)))
