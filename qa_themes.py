#!/usr/bin/env python3
"""qa_themes.py — apply each theme side and check that it works; screenshots go to /tmp/qa.
Usage (in the desktop session): python3 qa_themes.py <theme-id>[:light|:dark] ...   (no side = both)
Appends one JSON line per side to /tmp/qa/report.jsonl."""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.expanduser("~/.local/share/theme-toggle"))
import theme_toggle as tt  # noqa: E402

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf  # noqa: E402

HOME = tt.HOME
OUT = "/tmp/qa"
DOCK = {"macos-lion", "mac-os-x-leopard", "mac-os-x-jaguar", "mac-os-x-snow-leopard", "macos-big-sur",
        "nextstep", "catppuccin", "nord", "dracula", "synthwave"}
THEME_DIRS = [os.path.join(HOME, ".themes"), os.path.join(HOME, ".local/share/themes"), "/usr/share/themes"]
ICON_DIRS = [os.path.join(HOME, ".local/share/icons"), os.path.join(HOME, ".icons"), "/usr/share/icons"]


def q(ch, prop):
    r = tt.run("xfconf-query", "-c", ch, "-p", prop)
    return r.stdout.strip() if r.returncode == 0 else None


def find(dirs, name, sub):
    return any(os.path.isdir(os.path.join(d, name, sub)) or
               (sub == "" and os.path.isdir(os.path.join(d, name))) for d in dirs)


def css_errors(path):
    if not os.path.exists(path):
        return []
    errs = []
    p = Gtk.CssProvider()
    p.connect("parsing-error", lambda _p, sec, e: errs.append(f"line {sec.get_start_line() + 1}: {e.message}"))
    try:
        p.load_from_path(path)
    except Exception as e:  # noqa: BLE001
        errs.append(str(e))
    return errs


def window_geom(title_part):
    for line in tt.run("wmctrl", "-lG").stdout.splitlines():
        f = line.split(None, 7)
        if len(f) == 8 and title_part in f[7]:
            return [int(v) for v in f[2:6]]
    return None


def brightness(png, geom):
    """Average brightness (0-255) of the middle of the file window's icon area."""
    if not geom:
        return None
    x, y, w, h = geom
    pb = GdkPixbuf.Pixbuf.new_from_file(png)
    cx, cy, cw, ch = x + int(w * 0.35), y + int(h * 0.45), int(w * 0.5), int(h * 0.35)
    cx, cy = max(0, cx), max(0, cy)
    cw, ch = min(cw, pb.get_width() - cx), min(ch, pb.get_height() - cy)
    sub = pb.new_subpixbuf(cx, cy, cw, ch).scale_simple(40, 20, GdkPixbuf.InterpType.BILINEAR)
    px, n, stride = sub.get_pixels(), sub.get_n_channels(), sub.get_rowstride()
    tot = cnt = 0
    for yy in range(sub.get_height()):
        for xx in range(sub.get_width()):
            i = yy * stride + xx * n
            tot += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]
            cnt += 1
    return round(tot / cnt)


def close_thunar():
    tt.run("thunar", "-q")
    for _ in range(6):
        if "Thunar" not in tt.run("wmctrl", "-l").stdout:
            break
        tt.run("wmctrl", "-c", " - Thunar")
        time.sleep(0.4)


def check(tid, mode):
    t = tt.load_theme(tid)
    tt.apply_theme(tid, log=lambda s: None, mode=mode)
    time.sleep(4)
    tt.run("wmctrl", "-r", "Theme Toggle", "-t", "1")
    r = {"theme": tid, "mode": mode, "problems": [], "notes": []}
    gtk, icons, cursor = q("xsettings", "/Net/ThemeName"), q("xsettings", "/Net/IconThemeName"), \
        q("xsettings", "/Gtk/CursorThemeName")
    wm = q("xfwm4", "/general/theme")
    r.update(gtk=gtk, icons=icons, cursor=cursor, wm=wm)
    if gtk and not find(THEME_DIRS, gtk, "gtk-3.0"):
        r["problems"].append(f"window theme '{gtk}' not installed")
    if wm and not find(THEME_DIRS, wm, "xfwm4"):
        r["notes"].append(f"title-bar style '{wm}' has no xfwm4 part (falls back to Default)")
    if icons and not find(ICON_DIRS, icons, ""):
        r["problems"].append(f"icon theme '{icons}' not installed")
    if cursor and not find(ICON_DIRS, cursor, "cursors"):
        r["problems"].append(f"cursor theme '{cursor}' not installed")
    for proc in ("xfce4-panel", "xfdesktop", "xfwm4", "xfsettingsd"):
        if not tt.running(proc):
            r["problems"].append(f"{proc} not running")
    dock = tt.running("plank")
    if dock != (tid in DOCK):
        r["problems"].append(f"dock running={dock}, expected {tid in DOCK}")
    if os.path.exists(tt.PLANK_AUTOSTART) != (tid in DOCK):
        r["problems"].append("dock autostart setting is wrong")
    imgs = set(re.findall(r'name="last-image" type="string" value="([^"]*)"',
                          open(os.path.join(tt.XFCONF_DIR, "xfce4-desktop.xml")).read())
               if os.path.exists(os.path.join(tt.XFCONF_DIR, "xfce4-desktop.xml")) else [])
    r["wallpaper"] = sorted(os.path.basename(i) for i in imgs)
    for i in imgs:
        if not os.path.exists(i):
            r["problems"].append(f"wallpaper missing: {i}")
    w = tt.whisker_id() if hasattr(tt, "whisker_id") else None
    for line in tt.run("xfconf-query", "-c", "xfce4-panel", "-lv").stdout.splitlines():
        p = line.split()
        if len(p) == 2 and p[1] == "whiskermenu" and p[0].count("/") == 2:
            w = p[0]
    icon = q("xfce4-panel", (w or "/plugins/plugin-1") + "/button-icon")
    r["start_icon"] = icon
    if icon and icon.startswith("/") and not os.path.exists(icon):
        r["problems"].append(f"menu button icon missing: {icon}")
    for d in sorted(os.listdir(tt.PANEL_DIR)) if os.path.isdir(tt.PANEL_DIR) else []:
        if d.startswith("launcher-"):
            for f in os.listdir(os.path.join(tt.PANEL_DIR, d)):
                if "Exec=firefox" in open(os.path.join(tt.PANEL_DIR, d, f), errors="replace").read():
                    r["problems"].append("Firefox pinned on the panel")
    favs = tt.run("xfconf-query", "-c", "xfce4-panel", "-p", (w or "/plugins/plugin-1") + "/favorites").stdout
    if "firefox" in favs:
        r["problems"].append("Firefox in menu favourites")
    errs = css_errors(tt.GTK_CSS)
    if errs:
        r["problems"].append("gtk.css errors: " + "; ".join(errs[:3]))
    # screenshot with a file window, measure light/dark
    close_thunar()
    subprocess.Popen(["thunar", HOME], start_new_session=True, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    time.sleep(4)
    tt.run("wmctrl", "-r", "Theme Toggle", "-t", "1")
    shot = os.path.join(OUT, f"{tid}-{mode}.png")
    tt.run("xfce4-screenshooter", "-f", "-s", shot)
    b = brightness(shot, window_geom("Thunar"))
    r["window_brightness"] = b
    if b is not None and mode == "dark" and b > 110:
        r["problems"].append(f"dark side has a light file window (brightness {b})")
    if b is not None and mode == "light" and b < 120:
        r["problems"].append(f"light side has a dark file window (brightness {b})")
    close_thunar()
    # screenshot with the menu open
    tt.run("xfce4-popup-whiskermenu")
    time.sleep(2)
    tt.run("xfce4-screenshooter", "-f", "-s", os.path.join(OUT, f"{tid}-{mode}-menu.png"))
    tt.run("xfce4-popup-whiskermenu")
    time.sleep(1)
    zombies = [l for l in tt.run("ps", "-eo", "stat=,comm=").stdout.splitlines()
               if l.startswith("Z") and "plank" in l]
    if zombies:
        r["notes"].append(f"{len(zombies)} zombie dock process(es) exist (owned by an old app)")
    with open(os.path.join(OUT, "report.jsonl"), "a") as f:
        f.write(json.dumps(r) + "\n")
    print(f"{tid:24} {mode:5} {'OK' if not r['problems'] else 'PROBLEMS: ' + ' | '.join(r['problems'])}",
          flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for arg in sys.argv[1:]:
        tid, _, side = arg.partition(":")
        t = tt.load_theme(tid)
        for m in ([side] if side else tt.theme_modes(t)):
            check(tid, m)
