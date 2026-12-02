"""生成应用图标 assets/nextbuds.ico。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"
SIZES = [16, 20, 24, 32, 48, 64, 128, 256]


def draw_icon(size: int) -> Image.Image:
    scale = size / 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fg = (27, 27, 27, 255)
    pad = int(10 * scale)
    stroke = max(2, int(5 * scale))

    box = (pad, pad, size - pad, int(size * 0.62))
    draw.arc(box, start=180, end=360, fill=fg, width=stroke)

    pad_w = int(13 * scale)
    pad_h = int(19 * scale)
    pad_y = int(36 * scale)
    left_x = int(8 * scale)
    right_x = size - left_x - pad_w
    radius = pad_w // 2
    draw.rounded_rectangle((left_x, pad_y, left_x + pad_w, pad_y + pad_h), radius=radius, fill=fg)
    draw.rounded_rectangle((right_x, pad_y, right_x + pad_w, pad_y + pad_h), radius=radius, fill=fg)
    return img


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    images = [draw_icon(s) for s in SIZES]
    ico_path = OUT_DIR / "nextbuds.ico"
    images[-1].save(ico_path, format="ICO", sizes=[(s, s) for s in SIZES])
    images[-1].save(OUT_DIR / "nextbuds.png")
    print(f"written {ico_path}")


if __name__ == "__main__":
    main()
