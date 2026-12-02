"""从 assets/app-icon.svg 生成 assets/nextbuds.ico（复用 app/icon.py 的渲染）。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from PIL import Image
from PySide6.QtWidgets import QApplication

from icon import SIZES, render

OUT = ROOT / "assets" / "nextbuds.ico"


def main() -> None:
    app = QApplication(sys.argv)
    files = {}
    for size in SIZES:
        image = render(size)
        if image is None:
            raise SystemExit("缺少 assets/app-icon.svg")
        path = ROOT / "assets" / f"_icon_{size}.png"
        image.save(str(path))
        files[size] = path

    base = Image.open(files[256]).convert("RGBA")
    base.save(
        OUT,
        format="ICO",
        sizes=[(s, s) for s in SIZES],
        append_images=[Image.open(files[s]).convert("RGBA") for s in SIZES if s != 256],
    )
    base.save(ROOT / "assets" / "_icon_preview.png")
    for size in (16, 32, 48, 64, 128, 256):
        Image.open(files[size]).convert("RGBA").save(ROOT / "assets" / f"_icon_preview_{size}.png")

    for path in files.values():
        path.unlink(missing_ok=True)

    print(f"已生成 {OUT}")
    app.quit()


if __name__ == "__main__":
    main()
