"""Generates assets/icon.ico and assets/icon.png (custom app icon)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
S = 1024


def lerp(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def build_image() -> Image.Image:
    top = (108, 148, 255)
    bottom = (128, 82, 235)

    # vertical gradient
    grad = Image.new("RGB", (1, S))
    for y in range(S):
        grad.putpixel((0, y), lerp(top, bottom, y / (S - 1)))
    canvas = grad.resize((S, S), Image.Resampling.BILINEAR).convert("RGBA")

    # soft radial glow in the upper left
    glow = Image.new("L", (S, S), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-S * 0.35, -S * 0.5, S * 0.85, S * 0.65), fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(S // 12))
    white = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    white.putalpha(glow)
    canvas = Image.alpha_composite(canvas, white)

    # rounded square mask
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1),
                                           radius=int(S * 0.235), fill=255)
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(canvas, (0, 0), mask)

    # inner highlight ring
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle((S * 0.055, S * 0.055, S * 0.945, S * 0.945),
                         radius=int(S * 0.19), outline=(255, 255, 255, 48),
                         width=max(2, int(S * 0.008)))
    icon = Image.alpha_composite(icon, ring)

    # check mark
    check = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(check)
    pts = [(S * 0.285, S * 0.525), (S * 0.44, S * 0.675), (S * 0.735, S * 0.345)]
    width = int(S * 0.085)
    cd.line(pts, fill=(255, 255, 255, 255), width=width, joint="curve")
    for x, y in (pts[0], pts[1], pts[2]):
        cd.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2),
                   fill=(255, 255, 255, 255))
    # soft shadow under the check
    shadow = check.filter(ImageFilter.GaussianBlur(S // 40))
    shadow.putalpha(shadow.getchannel("A").point(lambda a: a // 3))
    shadow_layer = Image.new("RGBA", (S, S), (20, 20, 60, 0))
    shadow_layer.putalpha(shadow.getchannel("A"))
    icon = Image.alpha_composite(icon, shadow_layer)
    icon = Image.alpha_composite(icon, check)

    # small accent spark, top right
    spark = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spark)
    cx, cy, r = S * 0.745, S * 0.225, S * 0.052
    sd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 190))
    icon = Image.alpha_composite(icon, spark)
    return icon


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    icon = build_image()
    icon.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "icon.png")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(
        ASSETS / "icon.ico", format="ICO", sizes=sizes)
    print("wrote", ASSETS / "icon.ico")
    print("wrote", ASSETS / "icon.png")


if __name__ == "__main__":
    main()
