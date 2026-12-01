"""App icons drawn in code (no image files to ship)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def mic_icon(recording: bool = False, size: int = 64) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    bg = QColor("#c62828") if recording else QColor("#1e5aa8")
    p.setBrush(bg)
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
    s = size / 64.0
    p.setBrush(QColor("white"))
    body = QPainterPath()
    body.addRoundedRect(QRectF(24 * s, 12 * s, 16 * s, 26 * s), 8 * s, 8 * s)
    p.drawPath(body)
    pen = QPen(QColor("white"), 4 * s)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(18 * s, 20 * s, 28 * s, 26 * s), 180 * 16, 180 * 16)
    p.drawLine(int(32 * s), int(46 * s), int(32 * s), int(53 * s))
    p.drawLine(int(24 * s), int(53 * s), int(40 * s), int(53 * s))
    p.end()
    return QIcon(pm)
