#!/usr/bin/env python3
"""check_install.py — check that every installed Theme Toggle theme has what it needs.

For each theme side it checks the GTK, window (xfwm4), icon, cursor and dock themes, the
wallpaper and the menu-button icon, plus leftover @HOME@ placeholders or another user's home
folder. Nothing on the desktop is changed. Exit status 1 when something is missing.
"""
import glob
import html
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
THEMES = os.path.join(HOME, ".local/share/theme-toggle/themes")
THEME_DIRS = [os.path.join(HOME, ".themes"), os.path.join(HOME, ".local/share/themes"), "/usr/share/themes"]
ICON_DIRS = [os.path.join(HOME, ".local/share/icons"), os.path.join(HOME, ".icons"), "/usr/share/icons"]
PLANK_DIRS = [os.path.join(HOME, ".local/share/plank/themes"), "/usr/share/plank/themes"]


def found(dirs, name, sub=""):
    return any(os.path.isdir(os.path.join(d, name, sub)) for d in dirs)


def xml_values(path):
    with open(path, errors="replace") as f:
        text = f.read()
    return [(n, html.unescape(v)) for n, v in
            re.findall(r'name="([^"]+)" type="string" value="([^"]*)"', text)]


def check_side(tid, mode, vdir, meta):
    problems = []
    for xml in glob.glob(os.path.join(vdir, "xfconf", "*.xml")):
        channel = os.path.basename(xml)[:-4]
        for name, value in xml_values(xml):
            if channel == "xsettings" and name == "ThemeName" and not found(THEME_DIRS, value, "gtk-3.0"):
                problems.append(f"GTK theme {value!r}")
            elif channel == "xsettings" and name == "IconThemeName" and not found(ICON_DIRS, value):
                problems.append(f"icon theme {value!r}")
            elif channel == "xsettings" and name == "CursorThemeName" and not found(ICON_DIRS, value, "cursors"):
                problems.append(f"cursor theme {value!r}")
            elif channel == "xfwm4" and name == "theme" and not found(THEME_DIRS, value, "xfwm4"):
                problems.append(f"window theme {value!r}")
            elif name in ("last-image", "button-icon") and value.startswith("/") and not os.path.exists(value):
                problems.append(f"file {value}")
    dconf = os.path.join(vdir, "plank.dconf")
    if os.path.exists(dconf):
        for value in re.findall(r"^theme='([^']*)'", open(dconf).read(), re.M):
            if value not in ("Default", "Transparent", "Gtk+") and not found(PLANK_DIRS, value):
                problems.append(f"dock theme {value!r}")
    for path in glob.glob(os.path.join(vdir, "panel", "*.rc")):
        for value in re.findall(r"^button-icon=(/.*)$", open(path, errors="replace").read(), re.M):
            if not os.path.exists(value):
                problems.append(f"file {value}")
    return problems


def leftovers():
    """Text files that still hold the @HOME@ placeholder or another user's home folder."""
    bad = []
    other_home = re.compile(r"/home/(?!" + re.escape(os.path.basename(HOME)) + r"/)[^/\s\"'<>]+/")
    for root, _, files in os.walk(THEMES):
        for f in files:
            if f.endswith(".png"):
                continue
            p = os.path.join(root, f)
            text = open(p, errors="replace").read()
            if "@HOME@" in text or (HOME.startswith("/home/") and other_home.search(text)):
                bad.append(os.path.relpath(p, THEMES))
    return bad


def main():
    total = 0
    for tdir in sorted(glob.glob(os.path.join(THEMES, "*"))):
        tid = os.path.basename(tdir)
        if tid.startswith("_") or not os.path.exists(os.path.join(tdir, "theme.json")):
            continue
        meta = json.load(open(os.path.join(tdir, "theme.json")))
        for mode in ("light", "dark"):
            vdir = os.path.join(tdir, mode)
            if not os.path.isdir(vdir):
                continue
            problems = check_side(tid, mode, vdir, meta)
            if not os.path.exists(os.path.join(vdir, "preview.png")):
                problems.append("no preview picture yet (cosmetic)")
            problems = sorted(set(problems))
            if problems:
                print(f"{tid} ({mode}): " + "; ".join(problems))
                total += sum(1 for p in problems if "cosmetic" not in p)
        dark = meta.get("dark_options", {})
        if dark.get("gtk_theme") and not found(THEME_DIRS, dark["gtk_theme"], "gtk-3.0"):
            print(f"{tid} (dark): GTK theme {dark['gtk_theme']!r}")
            total += 1
    for p in leftovers():
        print("unreplaced home path:", p)
        total += 1
    print("check: OK, every theme has what it needs" if not total else f"check: {total} problem(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
