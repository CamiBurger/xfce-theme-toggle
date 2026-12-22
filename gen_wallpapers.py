#!/usr/bin/env python3
"""Draw the homemade wallpapers used by the extra Theme Toggle themes (1280x800 PNGs)."""
import math
import os
import random
import sys

import cairo

W, H = 1280, 800
OUT = os.path.expanduser("~/.local/share/backgrounds/theme-toggle")


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def canvas():
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    return s, cairo.Context(s)


def save(s, name):
    os.makedirs(OUT, exist_ok=True)
    s.write_to_png(os.path.join(OUT, name + ".png"))


def solid(name, color):
    s, c = canvas()
    c.set_source_rgba(*hexc(color))
    c.paint()
    save(s, name)


def linear(name, stops, angle=90):
    s, c = canvas()
    a = math.radians(angle)
    dx, dy = math.cos(a) * W / 2, math.sin(a) * H / 2
    g = cairo.LinearGradient(W / 2 - dx, H / 2 - dy, W / 2 + dx, H / 2 + dy)
    for off, col in stops:
        g.add_color_stop_rgba(off, *hexc(col))
    c.set_source(g)
    c.paint()
    return s, c


def glow(c, x, y, rx, ry, color, alpha):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    g.add_color_stop_rgba(0, *hexc(color, alpha))
    g.add_color_stop_rgba(1, *hexc(color, 0))
    c.set_source(g)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.fill()
    c.restore()


def stars(c, n, seed, alpha=0.8):
    r = random.Random(seed)
    for _ in range(n):
        c.set_source_rgba(1, 1, 1, r.random() * alpha)
        c.arc(r.random() * W, r.random() * H, r.random() * 1.2 + 0.2, 0, 2 * math.pi)
        c.fill()


def aurora(name, dark):
    s, c = linear(name, [(0, "#0b0820" if dark else "#2a1b5e"), (1, "#24124a" if dark else "#6b4bb0")])
    stars(c, 260 if dark else 120, 7)
    for i, (col, y) in enumerate((("#c04cff", 0.55), ("#ff5fb0", 0.62), ("#5f7bff", 0.48))):
        for k in range(18):
            glow(c, W * (k / 17), H * (y + 0.08 * math.sin(k / 2.5 + i)), 160, 260,
                 col, 0.10 if dark else 0.14)
    save(s, name)


def aqua_swoosh(name, dark):
    s, c = linear(name, [(0, "#0a2a5c" if dark else "#3a8ee6"), (1, "#020b1c" if dark else "#0b3d8c")])
    for i in range(7):
        c.set_line_width(70 - i * 8)
        c.set_source_rgba(1, 1, 1, 0.05 + i * 0.015)
        c.move_to(-100, H * (0.2 + i * 0.09))
        c.curve_to(W * 0.3, H * (0.9 - i * 0.05), W * 0.7, H * (0.1 + i * 0.04), W + 100, H * (0.6 + i * 0.05))
        c.stroke()
    save(s, name)


def platinum(name, dark):
    s, c = linear(name, [(0, "#3d3d6b" if dark else "#6f6fc0"), (1, "#1a1a33" if dark else "#9d8fd6")], 60)
    c.set_source_rgba(1, 1, 1, 0.05)
    for x in range(0, W, 8):
        for y in range(0, H, 8):
            if (x // 8 + y // 8) % 2 == 0:
                c.rectangle(x, y, 4, 4)
    c.fill()
    save(s, name)


def beams(name, base1, base2, beam, n=6):
    s, c = linear(name, [(0, base1), (1, base2)], 120)
    for i in range(n):
        c.save()
        c.translate(W * 0.62, H * 0.5)
        c.rotate(-0.9 + i * 0.32)
        g = cairo.LinearGradient(0, 0, W, 0)
        g.add_color_stop_rgba(0, *hexc(beam, 0.28))
        g.add_color_stop_rgba(1, *hexc(beam, 0))
        c.set_source(g)
        c.move_to(0, 0)
        c.line_to(W, -40)
        c.line_to(W, 40)
        c.close_path()
        c.fill()
        c.restore()
    glow(c, W * 0.62, H * 0.5, 260, 260, beam, 0.35)
    save(s, name)


def bloom(name, dark):
    s, c = linear(name, [(0, "#0d1b33" if dark else "#dfe9f7"), (1, "#152a52" if dark else "#c3d6f2")], 100)
    for i, col in enumerate(("#2f6fe0", "#4aa3ff", "#7b5cff", "#1e90c8")):
        c.save()
        c.translate(W / 2, H / 2 + 40)
        c.rotate(i * math.pi / 2.2)
        c.scale(1, 0.45)
        glow(c, 0, 0, 380, 380, col, 0.55 if dark else 0.45)
        c.restore()
    save(s, name)


def ubuntu(name, dark):
    s, c = linear(name, [(0, "#2c001e" if dark else "#77216f"), (0.6, "#5e2750" if dark else "#a8436f"),
                         (1, "#a0442a" if dark else "#e95420")], 70)
    for i in range(6):
        c.set_source_rgba(1, 1, 1, 0.04)
        c.arc(W * 0.8, H * 1.1, 300 + i * 120, 0, 2 * math.pi)
        c.set_line_width(26)
        c.stroke()
    save(s, name)


def palette_waves(name, bg, cols):
    s, c = canvas()
    c.set_source_rgba(*hexc(bg))
    c.paint()
    for i, col in enumerate(cols):
        y0 = H * (0.45 + i * 0.1)
        c.set_source_rgba(*hexc(col, 0.85))
        c.move_to(0, H)
        c.line_to(0, y0)
        for x in range(0, W + 20, 20):
            c.line_to(x, y0 + 30 * math.sin(x / 140 + i * 1.3))
        c.line_to(W, H)
        c.close_path()
        c.fill()
    save(s, name)


def synthwave(name, dark):
    sky = [(0, "#0b0221"), (0.55, "#3d0a5c"), (1, "#ff2a8a")] if dark else \
          [(0, "#a6d8ff"), (0.55, "#ffc4e8"), (1, "#ffe4b8")]
    s, c = linear(name, sky)
    sun_top, horizon = H * 0.18, H * 0.62
    g = cairo.LinearGradient(0, sun_top, 0, horizon)
    g.add_color_stop_rgba(0, *hexc("#ffe14d" if dark else "#ff9ec7"))
    g.add_color_stop_rgba(1, *hexc("#ff3d7f" if dark else "#c58cff"))
    c.set_source(g)
    c.arc(W / 2, horizon, horizon - sun_top, math.pi, 0)
    c.fill()
    c.set_source_rgba(*hexc("#0b0221" if dark else "#a6d8ff"))
    for i in range(6):
        y = horizon - 20 - i * 26
        c.rectangle(0, y, W, 3 + i * 1.2)
    c.fill()
    c.set_source_rgba(*hexc("#1a0433" if dark else "#f3e6ff"))
    c.rectangle(0, horizon, W, H - horizon)
    c.fill()
    c.set_source_rgba(*hexc("#ff2ad4" if dark else "#9b6cff", 0.9))
    c.set_line_width(2)
    for i in range(-20, 21):
        c.move_to(W / 2 + i * 12, horizon)
        c.line_to(W / 2 + i * 140, H)
    y, step = horizon, 6
    while y < H:
        c.move_to(0, y)
        c.line_to(W, y)
        y += step
        step *= 1.25
    c.stroke()
    save(s, name)


def matrix(name, dark):
    s, c = canvas()
    c.set_source_rgba(*hexc("#000000" if dark else "#f2fff2"))
    c.paint()
    c.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(16)
    r = random.Random(3)
    glyphs = "01アイウエオカキクケコサシスセソタチツテト$#@%&*+=<>"
    for col in range(0, W, 16):
        length, start = r.randint(8, 40), r.randint(-20, 50)
        for k in range(length):
            y = (start + k) * 18
            if 0 <= y <= H:
                fade = (k + 1) / length
                if dark:
                    c.set_source_rgba(0.6 if k == length - 1 else 0, 1, 0.3 if k == length - 1 else 0, fade * 0.9)
                else:
                    c.set_source_rgba(0, 0.45, 0.1, fade * 0.6)
                c.move_to(col, y)
                c.show_text(r.choice(glyphs))
    save(s, name)


def all_wallpapers():
    platinum("macos9-light", False); platinum("macos9-dark", True)
    aqua_swoosh("jaguar-light", False); aqua_swoosh("jaguar-dark", True)
    aurora("snowleopard-light", False); aurora("snowleopard-dark", True)
    solid("win2000-light", "#3a6ea5"); solid("win2000-dark", "#0d1f33")
    beams("win7-light", "#1565c0", "#0b2a66", "#8fd3ff"); beams("win7-dark", "#05132b", "#000814", "#2f7fd6")
    beams("win10-light", "#0063b1", "#00305c", "#bfe3ff", 5); beams("win10-dark", "#001a33", "#000000", "#0078d7", 5)
    bloom("win11-light", False); bloom("win11-dark", True)
    solid("beos-light", "#336698"); solid("beos-dark", "#10202f")
    solid("next-light", "#555566"); solid("next-dark", "#1c1c22")
    ubuntu("ubuntu-light", False); ubuntu("ubuntu-dark", True)
    palette_waves("catppuccin-light", "#eff1f5", ["#dce0e8", "#ccd0da", "#bcc0cc", "#8839ef"])
    palette_waves("catppuccin-dark", "#1e1e2e", ["#313244", "#45475a", "#585b70", "#cba6f7"])
    palette_waves("dracula-light", "#fffbeb", ["#f5e9c9", "#efdcb0", "#e8cfa0", "#a3144d"])
    synthwave("synthwave-light", False); synthwave("synthwave-dark", True)
    matrix("matrix-light", False); matrix("matrix-dark", True)
    solid("battery-light", "#c9cdd2"); solid("battery-dark", "#26282b")
    solid("bigclear-light", "#e8e8e8"); solid("bigclear-dark", "#000000")


if __name__ == "__main__":
    all_wallpapers()
    print("\n".join(sorted(os.listdir(OUT))))
