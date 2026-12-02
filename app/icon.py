"""应用图标：从 assets/app-icon.svg 渲染，统一 exe / 窗口 / 托盘使用。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

SIZES = (16, 20, 24, 32, 48, 64, 128, 256)

STYLE_FROM = "fill:#FFFFFF;stroke:#000000;stroke-miterlimit:10"
STYLE_DETAIL = "fill:#E8F0FF;stroke:#123A8C;stroke-width:18;stroke-linejoin:round;stroke-linecap:round"
STYLE_SOLID = "fill:#123A8C;stroke:#123A8C;stroke-width:10;stroke-linejoin:round;stroke-linecap:round"


def assets_dir() -> Path:
    root = getattr(sys, "_MEIPASS", None)
    if root:
        return Path(root) / "assets"
    return Path(__file__).resolve().parent.parent / "assets"


def svg_source(solid: bool = False) -> QByteArray | None:
    path = assets_dir() / "app-icon.svg"
    if not path.exists():
        return None
    style = STYLE_SOLID if solid else STYLE_DETAIL
    text = path.read_text(encoding="utf-8").replace(STYLE_FROM, style)
    return QByteArray(text.encode("utf-8"))


def render(size: int) -> QImage | None:
    source = svg_source(solid=size < 48)
    if source is None:
        return None
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    radius = size * 0.22
    painter.setPen(QPen(QColor(0, 0, 0, 26), max(1.0, size * 0.012)))
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(
        QRectF(size * 0.02, size * 0.02, size * 0.96, size * 0.96), radius, radius
    )
    inset = size * 0.13
    QSvgRenderer(source).render(
        painter, QRectF(inset, inset * 1.1, size - inset * 2, size - inset * 2.25)
    )
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in SIZES:
        image = render(size)
        if image is not None:
            icon.addPixmap(QPixmap.fromImage(image))
    return icon
