#!/usr/bin/env python3
"""make_wallpapers.py — create every wallpaper the bundled themes point to.

Drawn ones come from gen_wallpapers.py. The rest are the real default wallpapers of the systems
the themes copy, fetched by install.sh into $THEME_TOGGLE_SRC/real-wallpapers (they are not
part of this repository), cover-cropped to 1280x800 and, for some dark sides, darkened.
Missing downloads are reported and skipped; the theme then keeps its old wallpaper.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_themes as bt  # noqa: E402
import gen_wallpapers  # noqa: E402
from gi.repository import GdkPixbuf  # noqa: E402

REAL = [("macos9.jpg", 0), ("macos9.jpg", 0.55), ("jaguar.jpg", 0), ("jaguar.jpg", 0.5),
        ("leopard.jpg", 0), ("snowleopard.jpg", 0), ("bigsur-day.jpg", 0), ("bigsur-night.jpg", 0),
        ("win7-harmony.jpg", 0), ("win7-harmony.jpg", 0.45), ("win10-hero.jpg", 0),
        ("win11-bloom.jpg", 0), ("win11-bloom-dark.jpg", 0),
        ("ubuntu-1004.jpg", 0), ("ubuntu-1004.jpg", 0.35)]
missing = []


def cover(src, out):
    """Cover-crop src to 1280x800 and save it as out (JPEG or PNG by extension)."""
    if os.path.exists(out):
        return
    if not os.path.exists(src):
        missing.append(out)
        return
    pb = GdkPixbuf.Pixbuf.new_from_file(src)
    sw, sh = pb.get_width(), pb.get_height()
    tw, th = (sw, int(sw * 800 / 1280)) if sw * 800 / 1280 <= sh else (int(sh * 1280 / 800), sh)
    pb = pb.new_subpixbuf((sw - tw) // 2, (sh - th) // 2, tw, th).scale_simple(
        1280, 800, GdkPixbuf.InterpType.HYPER)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if out.lower().endswith(".png"):
        pb.savev(out, "png", [], [])
    else:
        pb.savev(out, "jpeg", ["quality"], ["92"])


def scaled(src, name, darken=0.0):
    if not os.path.exists(src):
        missing.append(name)
        return
    bt.scaled(src, name, darken)


def main():
    gen_wallpapers.all_wallpapers()

    teal = os.path.join(bt.BG, "win95-teal.png")
    if not os.path.exists(teal):
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 800)
        pb.fill(0x008080FF)
        os.makedirs(bt.BG, exist_ok=True)
        pb.savev(teal, "png", [], [])

    for name, darken in REAL:
        src = os.path.join(bt.REAL, name)
        if os.path.exists(src):
            bt.real(name, darken)
        else:
            missing.append(name)

    cover(os.path.join(bt.REAL, "xp-bliss.jpg"), os.path.join(bt.BG, "xp-bliss.jpg"))
    scaled(os.path.join(bt.BG, "xp-bliss.jpg"), "xp-bliss-night", 0.55)
    cover(os.path.join(bt.REAL, "lion.jpg"), os.path.join(bt.LION, "Andromeda Galaxy.jpg"))
    nord = os.path.join(bt.SRC, "WhiteSur-wallpapers/Wallpaper-nord")
    scaled(os.path.join(nord, "WhiteSur-nord-light.png"), "nord-light")
    scaled(os.path.join(nord, "WhiteSur-nord-dark.png"), "nord-dark")
    scaled(os.path.join(bt.SRC, "dracula-wallpaper/first-collection/base.png"), "dracula-dark")

    if missing:
        print("wallpapers: could not make (source not downloaded):", ", ".join(sorted(set(missing))))
    else:
        print("wallpapers: all made")


if __name__ == "__main__":
    main()
