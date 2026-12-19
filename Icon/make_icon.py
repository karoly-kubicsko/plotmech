#!/usr/bin/env python3
"""Draws the Gibbs Profile app icon: Icon/AppIcon.png, Icon/AppIcon.icns and the
256 px window icon gibbsapp/resources/AppIcon.png.

The artwork follows Apple's macOS icon grid: a 1024 x 1024 canvas with an
824 x 824 rounded-square ("squircle") body and a soft drop shadow. It shows a
free-energy profile (two reaction paths: level bars joined by dashed
connectors) with a ΔG‡ double arrow on a deep teal glass tile.

The previous icon (PyInstaller's default) is kept in Icon/previous/; build with
GIBBS_ICON=previous packaging/build_app.sh to use it.

Requirements: Python 3, Pillow, NumPy.  Usage: python3 Icon/make_icon.py
"""

import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
PNG_OUT = ROOT / "Icon" / "AppIcon.png"
ICNS_OUT = ROOT / "Icon" / "AppIcon.icns"

SIZE = 1024
SS = 2                      # supersampling of the body
BODY = 824
MARGIN = (SIZE - BODY) // 2


def rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    return np.array([int(hex_color[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float64)


def squircle_mask(n, size):
    c = (np.arange(n) + 0.5) / n * 2 - 1
    x, y = np.meshgrid(c, c)
    inside = (np.abs(x) ** 5 + np.abs(y) ** 5) <= 1
    return Image.fromarray((inside * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS)


def dashed(draw, p0, p1, colour, width, dash, gap):
    (x0, y0), (x1, y1) = p0, p1
    length = float(np.hypot(x1 - x0, y1 - y0))
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    s = 0.0
    while s < length:
        e = min(s + dash, length)
        draw.line([(x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)], fill=colour, width=width)
        s = e + gap


def draw_body():
    n = BODY * SS
    v, u = np.mgrid[0:n, 0:n] / n

    # Diagonal gradient (deep teal at the bottom left, indigo at the top right)
    # with a soft light bloom in the upper left: the "glass" highlight.
    t = np.clip(0.55 * u + 0.45 * (1 - v), 0, 1)[..., None]
    img = rgb("#062A33") * (1 - t) + rgb("#23307A") * t
    bloom = np.clip(1 - np.hypot(u - 0.25, v - 0.18) / 0.75, 0, 1) ** 2 * 0.32
    img = img * (1 - bloom[..., None]) + rgb("#8FD3FF") * bloom[..., None]
    body = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

    overlay = Image.new("RGBA", body.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Faint horizontal grid lines (energy levels) and the zero line.
    for k in range(1, 8):
        y = k * n / 8
        draw.line([(0.08 * n, y), (0.92 * n, y)],
                  fill=(255, 255, 255, 26), width=int(0.003 * n))

    # Energy profile: x positions of 5 steps, energies in [-1, 1] (up = higher G).
    xs = [0.16, 0.34, 0.52, 0.70, 0.86]
    half = 0.055

    def Y(g):
        return (0.53 - 0.33 * g) * n

    paths = [
        ((255, 159, 67), [0.0, 0.95, -0.15, 0.55, -0.95]),     # warm: higher barrier
        ((94, 234, 255), [0.0, 0.62, 0.12, 0.30, -0.65]),      # cool: lower barrier
    ]
    bar_w = int(0.030 * n)
    for colour, gs in paths:
        for i in range(len(xs) - 1):
            dashed(draw, ((xs[i] + half) * n, Y(gs[i])), ((xs[i + 1] - half) * n, Y(gs[i + 1])),
                   colour + (235,), int(0.012 * n), 0.028 * n, 0.020 * n)
        for x, g in list(zip(xs, gs))[1:]:
            draw.line([((x - half) * n, Y(g)), ((x + half) * n, Y(g))],
                      fill=colour + (255,), width=bar_w)

    # common start level (merged, as in the app)
    draw.line([((xs[0] - half) * n, Y(0.0)), ((xs[0] + half) * n, Y(0.0))],
              fill=(245, 248, 255, 255), width=bar_w)

    # ΔG‡ double arrow from the reactant level to the highest transition state,
    # with dotted guides, as drawn by the app.
    xa = (xs[1] + half + 0.075) * n
    y_lo, y_hi = Y(0.0), Y(0.95)
    white = (255, 255, 255, 240)
    for y, x_from in ((y_lo, (xs[0] + half) * n), (y_hi, (xs[1] + half) * n)):
        x = x_from + 0.01 * n
        while x < xa:
            draw.ellipse([x - 0.004 * n, y - 0.004 * n, x + 0.004 * n, y + 0.004 * n], fill=(255, 255, 255, 170))
            x += 0.022 * n
    head = 0.045 * n
    halo = (8, 30, 50, 255)
    draw.line([(xa, y_lo - head * 0.8), (xa, y_hi + head * 0.8)], fill=halo, width=int(0.034 * n))
    for y, s in ((y_hi, 1), (y_lo, -1)):
        draw.polygon([(xa, y - s * 0.012 * n), (xa - head * 0.75, y + s * (head + 0.01 * n)),
                      (xa + head * 0.75, y + s * (head + 0.01 * n))], fill=halo)
    draw.line([(xa, y_lo - head * 0.8), (xa, y_hi + head * 0.8)], fill=white, width=int(0.012 * n))
    for y, s in ((y_hi, 1), (y_lo, -1)):
        draw.polygon([(xa, y), (xa - head * 0.5, y + s * head), (xa + head * 0.5, y + s * head)], fill=white)

    glow = overlay.filter(ImageFilter.GaussianBlur(0.02 * n))
    body = Image.alpha_composite(body, glow)
    body = Image.alpha_composite(body, overlay)

    # Glass rim: a thin bright edge along the top.
    rim = Image.new("RGBA", body.size, (0, 0, 0, 0))
    ImageDraw.Draw(rim).rectangle([0, 0, n, int(0.012 * n)], fill=(255, 255, 255, 60))
    body = Image.alpha_composite(body, rim.filter(ImageFilter.GaussianBlur(0.006 * n)))

    body.putalpha(squircle_mask(n, n))
    return body.resize((BODY, BODY), Image.LANCZOS)


def draw_icon():
    body = draw_body()
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow_alpha = Image.new("L", (SIZE, SIZE), 0)
    shadow_alpha.paste(body.getchannel("A").point(lambda a: a * 0.3), (MARGIN, MARGIN + 10))
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow.putalpha(shadow_alpha.filter(ImageFilter.GaussianBlur(14)))
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.alpha_composite(body, (MARGIN, MARGIN))
    return canvas


ICNS_TYPES = [
    (b"icp4", 16), (b"icp5", 32), (b"ic11", 32), (b"ic12", 64), (b"ic07", 128),
    (b"ic13", 256), (b"ic08", 256), (b"ic14", 512), (b"ic09", 512), (b"ic10", 1024),
]


def write_icns(master, path):
    elements = b""
    for ostype, px in ICNS_TYPES:
        buf = io.BytesIO()
        master.resize((px, px), Image.LANCZOS).save(buf, format="PNG", optimize=True)
        data = buf.getvalue()
        elements += ostype + struct.pack(">I", 8 + len(data)) + data
    path.write_bytes(b"icns" + struct.pack(">I", 8 + len(elements)) + elements)


if __name__ == "__main__":
    icon = draw_icon()
    icon.save(PNG_OUT, optimize=True)
    write_icns(icon, ICNS_OUT)
    icon.resize((256, 256), Image.LANCZOS).save(ROOT / "gibbsapp" / "resources" / "AppIcon.png", optimize=True)
    print(f"wrote {PNG_OUT.relative_to(ROOT)} and {ICNS_OUT.relative_to(ROOT)}")
