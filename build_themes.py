#!/usr/bin/env python3
"""build_themes.py — build the light and dark sides of the extra Theme Toggle themes.

Each theme starts from a layout:
  mac   the macOS Lion clone (top menu bar + Plank dock), light or dark side
  win   stock Linux Mint (bottom panel), turned into a Windows taskbar with a Start button
  mint  stock Linux Mint (bottom panel) as it is
then changes window theme / icons / fonts / CSS / wallpaper, saves the side and takes a preview.
Run in the desktop session:  python3 build_themes.py <theme-id> [<theme-id> ...]
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.expanduser("~/.local/share/theme-toggle"))
import theme_toggle as tt  # noqa: E402

import gi  # noqa: E402
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

HOME = tt.HOME
ICONS = os.path.join(HOME, ".local/share/icons")
BG = os.path.join(HOME, ".local/share/backgrounds")
GEN = os.path.join(BG, "theme-toggle")
LION = os.path.join(HOME, "Pictures/Lion Wallpapers")
SRC = os.environ.get("THEME_TOGGLE_SRC") or os.path.join(HOME, "xfce-plank-setup/src")
REAL = os.path.join(SRC, "real-wallpapers")  # the systems' own default wallpapers


def real(src, darken=0.0):
    name = "real-" + os.path.splitext(src)[0] + (f"-dark{int(darken * 100)}" if darken else "")
    return scaled(os.path.join(REAL, src), name, darken)


PLANK = "net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/"


def gen(name):
    return os.path.join(GEN, name + ".png")


def x(ch, prop, kind, val):
    tt.xfconf(ch, prop, kind, val)


def log(s):
    print("   ", s, flush=True)


def whisker_id():
    for line in tt.run("xfconf-query", "-c", "xfce4-panel", "-lv").stdout.splitlines():
        p = line.split()
        if len(p) == 2 and p[1] == "whiskermenu" and p[0].count("/") == 2:
            return p[0]
    return "/plugins/plugin-1"


def scaled(src, name, darken=0.0):
    """Cover-crop an image to 1280x800 into GEN; optionally darken it (night version)."""
    png = src.lower().endswith(".png")
    out = os.path.join(GEN, name + (".png" if png else ".jpg"))
    if not os.path.exists(out):
        pb = GdkPixbuf.Pixbuf.new_from_file(src)
        sw, sh = pb.get_width(), pb.get_height()
        tw, th = (sw, int(sw * 800 / 1280)) if sw * 800 / 1280 <= sh else (int(sh * 1280 / 800), sh)
        pb = pb.new_subpixbuf((sw - tw) // 2, (sh - th) // 2, tw, th).scale_simple(
            1280, 800, GdkPixbuf.InterpType.HYPER)
        if darken:
            black = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, pb.get_has_alpha(), 8, 1280, 800)
            black.fill(0x000000FF)
            black.composite(pb, 0, 0, 1280, 800, 0, 0, 1, 1, GdkPixbuf.InterpType.NEAREST,
                            int(255 * darken))
        os.makedirs(GEN, exist_ok=True)
        if png:
            pb.savev(out, "png", [], [])
        else:
            pb.savev(out, "jpeg", ["quality"], ["92"])
    return out


# ----------------------------------------------------------------------------- CSS
DARK_OVERRIDE = """/* homemade dark version of a theme that has none */
@define-color theme_bg_color #2b2b2e; @define-color bg_color #2b2b2e;
@define-color theme_fg_color #e4e4e4; @define-color fg_color #e4e4e4;
@define-color theme_base_color #1d1d20; @define-color base_color #1d1d20;
@define-color theme_text_color #e8e8e8; @define-color text_color #e8e8e8;
@define-color insensitive_fg_color #8a8a8a; @define-color borders #111114;
window, .background, dialog, messagedialog, headerbar, .titlebar, toolbar, .toolbar,
menubar, statusbar, scrolledwindow, notebook, notebook > header, actionbar {
  background-color: #2b2b2e; background-image: none; color: #e4e4e4; border-color: #111114; }
.view, iconview, treeview, textview text, list, row, .sidebar, placessidebar, entry, spinbutton,
combobox box, .content-view {
  background-color: #1d1d20; background-image: none; color: #e8e8e8; }
.view:selected, row:selected, treeview:selected, iconview:selected {
  background-color: %ACCENT%; color: #ffffff; }
menu, .menu, .context-menu, popover, popover.background, tooltip, tooltip.background {
  background-color: #2b2b2e; background-image: none; color: #e4e4e4; }
menuitem:hover, menu menuitem:hover { background-color: %ACCENT%; color: #ffffff; }
button { color: #e4e4e4; }
label { color: inherit; }
"""

LION_LIGHT_BAR = """/* LION-MENUBAR-BEGIN */
.xfce4-panel.background { background-color: #e3e3e3; background-image: linear-gradient(to bottom, #f6f6f6, #d3d3d3); border-bottom: 1px solid #8e8e8e; }
.xfce4-panel.background label { color: #1a1a1a; text-shadow: 0 1px rgba(255,255,255,0.6); }
/* LION-MENUBAR-END */
"""
LION_DARK_BAR = """/* LION-MENUBAR-BEGIN (dark) */
.xfce4-panel.background { background-color: #2e2e2e; background-image: linear-gradient(to bottom, #4a4a4a, #262626); border-bottom: 1px solid #101010; }
.xfce4-panel.background label { color: #f0f0f0; text-shadow: 0 -1px rgba(0,0,0,0.6); }
/* LION-MENUBAR-END */
"""


# themes like Leopard/Cheetah draw light button images on the panel; on a dark bar those boxes hide
# the Apple logo and the white status icons, so the bar's buttons are made flat
DARK_BAR_BUTTONS = """/* PANEL-BUTTONS-FLAT */
.xfce4-panel.background button, .xfce4-panel.background button:checked,
.xfce4-panel.background button:active, .xfce4-panel.background .tasklist button {
  background-color: transparent; background-image: none; border-color: transparent; box-shadow: none; }
.xfce4-panel.background button:hover { background-color: rgba(255,255,255,0.12); background-image: none; }
headerbar button, .titlebar button, toolbar button {
  background-image: none; background-color: #3a3a3e; border-color: #1a1a1c; color: #e4e4e4; box-shadow: none; }
headerbar button:hover, .titlebar button:hover, toolbar button:hover { background-color: #48484d; }
"""


def bar(bg, fg, border=None):
    return (".xfce4-panel.background { background-color: %s; background-image: none; %s }\n"
            ".xfce4-panel.background label { color: %s; text-shadow: none; }\n"
            % (bg, f"border-bottom: 1px solid {border};" if border else "border: none;", fg))


def dark_override(accent="#3d7bd9"):
    return DARK_OVERRIDE.replace("%ACCENT%", accent)


def set_css(text):
    os.makedirs(os.path.dirname(tt.GTK_CSS), exist_ok=True)
    if text:
        with open(tt.GTK_CSS, "w") as f:
            f.write(text)
    elif os.path.exists(tt.GTK_CSS):
        os.remove(tt.GTK_CSS)


# ----------------------------------------------------------------------------- layout tweaks
def no_dock():
    tt.run("pkill", "-u", str(os.getuid()), "-x", "plank")
    tt.set_plank_autostart(False)


def plank_position(pos):
    tt.run("gsettings", "set", PLANK, "position", pos)


def plank_theme(name):
    tt.run("gsettings", "set", PLANK, "theme", name)


def compositor(on):
    x("xfwm4", "/general/use_compositing", "bool", "true" if on else "false")


def panel_top():
    x("xfce4-panel", "/panels/panel-1/position", "string", "p=6;x=0;y=0")


def panel_size(size, icon=None):
    x("xfce4-panel", "/panels/panel-1/size", "uint", size)
    if icon:
        x("xfce4-panel", "/panels/panel-1/icon-size", "uint", icon)


def center_taskbar():
    """Windows 11: icons only, with expanding separators either side of the start/apps group."""
    ids = [int(v) for v in tt.run("xfconf-query", "-c", "xfce4-panel", "-p",
                                  "/panels/panel-1/plugin-ids").stdout.splitlines()[2:] if v.strip().isdigit()]
    if 40 in ids:
        return
    x("xfce4-panel", "/plugins/plugin-40", "string", "separator")
    x("xfce4-panel", "/plugins/plugin-40/expand", "bool", "true")
    x("xfce4-panel", "/plugins/plugin-40/style", "uint", 0)
    for pid in ids:
        kind = tt.run("xfconf-query", "-c", "xfce4-panel", "-p", f"/plugins/plugin-{pid}").stdout.strip()
        if kind == "tasklist":
            x("xfce4-panel", f"/plugins/plugin-{pid}/show-labels", "bool", "false")
            x("xfce4-panel", f"/plugins/plugin-{pid}/flat-buttons", "bool", "true")
        if kind == "showdesktop":
            ids.remove(pid)
            ids.append(pid)  # Windows keeps "show desktop" at the far right
    new = [40] + ids
    args = ["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-1/plugin-ids", "--force-array"]
    for v in new:
        args += ["-t", "int", "-s", str(v)]
    tt.run(*args)


def start_button(label, icon, show_label=True):
    w = whisker_id()
    x("xfce4-panel", w + "/show-button-title", "bool", "true" if show_label and label else "false")
    if label:
        x("xfce4-panel", w + "/button-title", "string", label)
    x("xfce4-panel", w + "/show-button-icon", "bool", "true")
    x("xfce4-panel", w + "/button-icon", "string", icon)


def apple_logo(dark):
    x("xfce4-panel", whisker_id() + "/button-icon", "string",
      os.path.join(ICONS, "apple-logo-light.svg" if dark else "apple-logo-dark.svg"))


# ----------------------------------------------------------------------------- build one side
def look(gtk=None, wm=None, icons=None, cursor=None, font=None, title_font=None, buttons=None,
         cursor_size=None):
    if gtk:
        x("xsettings", "/Net/ThemeName", "string", gtk)
    if wm or gtk:
        x("xfwm4", "/general/theme", "string", wm or gtk)
    if icons:
        x("xsettings", "/Net/IconThemeName", "string", icons)
    if cursor:
        x("xsettings", "/Gtk/CursorThemeName", "string", cursor)
    if cursor_size:
        x("xsettings", "/Gtk/CursorThemeSize", "int", cursor_size)
    if font:
        x("xsettings", "/Gtk/FontName", "string", font)
    if title_font:
        x("xfwm4", "/general/title_font", "string", title_font)
    if buttons == "right":
        x("xfwm4", "/general/button_layout", "string", "O|HMC")
        x("xfwm4", "/general/title_alignment", "string", "left")
    elif buttons == "left":
        x("xfwm4", "/general/button_layout", "string", "CHM|")
        x("xfwm4", "/general/title_alignment", "string", "center")


def base(layout, mode):
    if layout == "mac":
        tt.apply_theme("macos-lion", log=lambda s: None, mode=mode)
    else:
        tt.apply_theme("linux-mint", log=lambda s: None, mode="light")
        no_dock()
        if layout == "win":
            for p in ("show_frame_shadow", "show_popup_shadow", "show_dock_shadow"):
                x("xfwm4", "/general/" + p, "bool", "false")


def tidy_windows():
    """Close preview file windows and keep any open Theme Toggle window out of the screenshots."""
    for _ in range(6):
        if "Thunar" not in tt.run("wmctrl", "-l").stdout:
            break
        tt.run("wmctrl", "-c", "Thunar")
        tt.run("wmctrl", "-c", " - Thunar")
        time.sleep(0.5)
    tt.run("wmctrl", "-r", "Theme Toggle", "-t", "1")


DESKTOP_LABELS_DARK = """/* DESKTOP-LABELS-DARK */
XfdesktopIconView.view, XfdesktopIconView.view.label, .xfdesktop-icon-view.view { color: #1a1a1a; text-shadow: none; }
XfdesktopIconView.view:active, .xfdesktop-icon-view.view:active { color: #ffffff; }
"""


def corner_is_light(wallpaper):
    """True when the top-left of the wallpaper (where desktop icons sit) is light."""
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(wallpaper, 1280, 800, False)
    except Exception:  # noqa: BLE001
        return False
    sub = pb.new_subpixbuf(0, 30, 220, 140).scale_simple(22, 14, GdkPixbuf.InterpType.BILINEAR)
    px, n, st = sub.get_pixels(), sub.get_n_channels(), sub.get_rowstride()
    vals = [0.299 * px[y * st + x * n] + 0.587 * px[y * st + x * n + 1] + 0.114 * px[y * st + x * n + 2]
            for y in range(sub.get_height()) for x in range(sub.get_width())]
    return sum(vals) / len(vals) > 150


def label_css(wallpaper):
    """Dark desktop-icon labels on light wallpapers (the default white labels vanish there)."""
    if not wallpaper or not corner_is_light(wallpaper):
        return
    css = open(tt.GTK_CSS).read() if os.path.exists(tt.GTK_CSS) else ""
    if "DESKTOP-LABELS-DARK" not in css:
        set_css(css + DESKTOP_LABELS_DARK)


def finish(tid, name, desc, mode, wallpaper):
    label_css(wallpaper)
    tidy_windows()
    tt.run("xfce4-panel", "-r")
    time.sleep(3)
    tt.set_wallpaper(wallpaper)
    time.sleep(1.5)
    tt.save_snapshot(tid, name, desc, mode=mode)
    tt.run("thunar", "-q")  # the background Thunar would keep the old look
    time.sleep(1)
    subprocess.Popen(["thunar", HOME], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    tt.run("wmctrl", "-r", "Theme Toggle", "-t", "1")
    tt.take_preview(tid, delay=1, mode=mode)
    tidy_windows()
    log(f"saved {tid} ({mode})")


# ----------------------------------------------------------------------------- the themes
def t_leopard(mode):  # existing theme: only its dark side is new
    if mode == "light":
        return
    base("mac", "dark")
    look(gtk="OS-X-Leopard", wm="WhiteSur-Dark-solid", icons="WhiteSur-dark")
    set_css(dark_override("#3d7bd9") + LION_DARK_BAR + DARK_BAR_BUTTONS)
    finish("mac-os-x-leopard", "Mac OS X Leopard", "Leopard Aqua windows, Lucida Grande, top bar + dock",
           "dark", real("leopard.jpg"))


def t_win95(mode):
    if mode == "light":
        return
    tt.apply_theme("windows-95", log=lambda s: None, mode="light")
    no_dock()
    set_css(dark_override("#000080"))
    finish("windows-95", "Windows 95", "Chicago95: grey taskbar, Start button, teal desktop", "dark",
           gen("win2000-dark"))


def t_xp(mode):
    if mode == "light":
        return
    tt.apply_theme("windows-xp", log=lambda s: None, mode="light")
    look(gtk="Windows XP Royale Dark")
    no_dock()
    css = open(tt.GTK_CSS).read() if os.path.exists(tt.GTK_CSS) else ""
    css = dark_override("#316ac5") + css
    css = css.replace("#245edb", "#1b1b1b").replace("#3168d5", "#3a3a3a").replace("#4993e6", "#4a4a4a") \
             .replace("#2157d7", "#202020").replace("#2663e0", "#262626").replace("#1941a5", "#0c0c0c")
    set_css(css)
    finish("windows-xp", "Windows XP", "Luna blue taskbar, green Start button, Bliss wallpaper", "dark",
           scaled(os.path.join(BG, "xp-bliss.jpg"), "xp-bliss-night", darken=0.55))


def mac_theme(tid, name, desc, mode, gtk_l, gtk_d, wall_l, wall_d, wm_l=None, wm_d=None,
              icons_l="WhiteSur-light", icons_d="WhiteSur-dark", css_l=None, css_d=None, dock=True,
              font=None, accent="#3d7bd9", homemade_dark=False, after=None):
    dark = mode == "dark"
    base("mac", mode)
    look(gtk=gtk_d if dark else gtk_l, wm=(wm_d if dark else wm_l), icons=icons_d if dark else icons_l,
         font=font, title_font=(font.replace(" 10", " Bold 10") if font else None))
    css = (css_d if dark else css_l)
    if css is None:
        css = LION_DARK_BAR if dark else LION_LIGHT_BAR
    if dark and homemade_dark:
        css = dark_override(accent) + css + DARK_BAR_BUTTONS
    set_css(css)
    apple_logo(dark)
    if not dock:
        no_dock()
    if after:
        after(mode)
    finish(tid, name, desc, mode, wall_d if dark else wall_l)


def win_theme(tid, name, desc, mode, gtk_l, gtk_d, wall_l, wall_d, icons_l, icons_d, start, start_icon,
              css_l="", css_d="", panel=32, font="Sans 9", title_font="Sans Bold 9", wm_l=None, wm_d=None,
              homemade_dark=False, accent="#3d7bd9", cursor=None, after=None):
    dark = mode == "dark"
    base("win", mode)
    look(gtk=gtk_d if dark else gtk_l, wm=wm_d if dark else wm_l, icons=icons_d if dark else icons_l,
         font=font, title_font=title_font, buttons="right", cursor=cursor)
    panel_size(panel)
    start_button(start, start_icon)
    css = css_d if dark else css_l
    if dark and homemade_dark:
        css = dark_override(accent) + (css or "")
    set_css(css)
    if after:
        after(mode)
    finish(tid, name, desc, mode, wall_d if dark else wall_l)


CHICAGO_START = os.path.join(ICONS, "Chicago95/places/24/start-here.png")


def t_macos9(mode):
    mac_theme("mac-os-9", "Mac OS 9", "Platinum grey windows, striped title bars, no dock", mode,
              "Mac-OS-9", "Mac-OS-9", real("macos9.jpg"), real("macos9.jpg", 0.55), wm_l="Default", wm_d="Default",
              icons_l="Chicago95", icons_d="Chicago95", dock=False, homemade_dark=True, accent="#6666cc",
              css_l=bar("#dddddd", "#000000", "#777777"), css_d=bar("#333336", "#eeeeee", "#000000"))


def t_jaguar(mode):
    mac_theme("mac-os-x-jaguar", "Mac OS X Jaguar", "Early Aqua: pinstripes, jelly buttons, blue swoosh", mode,
              "Mac-OS-X-Cheetah", "Mac-OS-X-Cheetah", real("jaguar.jpg"), real("jaguar.jpg", 0.5),
              icons_l="Mac-OS-X-Cheetah", icons_d="Mac-OS-X-Cheetah", homemade_dark=True,
              wm_l="WhiteSur-Light-solid", wm_d="WhiteSur-Dark-solid",
              css_l=bar("rgba(250,250,250,0.92)", "#000000", "#999999"))


def t_snowleopard(mode):
    mac_theme("mac-os-x-snow-leopard", "Mac OS X Snow Leopard", "Leopard Aqua windows, purple aurora", mode,
              "OS-X-Leopard", "OS-X-Leopard", real("snowleopard.jpg"), real("snowleopard.jpg"),
              wm_l="WhiteSur-Light-solid", wm_d="WhiteSur-Dark-solid", homemade_dark=True)


def t_bigsur(mode):
    mac_theme("macos-big-sur", "macOS Big Sur", "Modern macOS: rounded windows, translucent menu bar", mode,
              "WhiteSur-Light-solid", "WhiteSur-Dark-solid",
              real("bigsur-day.jpg"), real("bigsur-night.jpg"),
              font="Inter 10", css_l=bar("rgba(246,246,246,0.80)", "#1a1a1a"),
              css_d=bar("rgba(30,30,30,0.80)", "#f0f0f0"))


def t_next(mode):
    mac_theme("nextstep", "NeXTSTEP", "Grey and black, dock down the right side", mode,
              "Windows-Classic", "Windows-Classic", gen("next-light"), gen("next-dark"),
              wm_l="Default", wm_d="Default", icons_l="Chicago95", icons_d="Chicago95",
              css_l=bar("#aaaaaa", "#000000", "#000000"), css_d=bar("#111111", "#dddddd", "#000000"),
              homemade_dark=True, accent="#555555", after=lambda m: plank_position("right"))


def t_win2000(mode):
    win_theme("windows-2000", "Windows 2000", "Classic grey windows, gradient title bars, blue desktop", mode,
              "Windows-Classic", "Windows-Classic", gen("win2000-light"), gen("win2000-dark"),
              "Chicago95", "Chicago95", "Start", CHICAGO_START, panel=30, homemade_dark=True, accent="#0a246a")


WIN7_BAR = """.xfce4-panel.background { background-color: rgba(18,42,74,0.88);
  background-image: linear-gradient(to bottom, rgba(110,150,200,0.55), rgba(20,45,80,0.85) 45%, rgba(10,25,50,0.92));
  border-top: 1px solid rgba(160,200,255,0.5); }
.xfce4-panel.background label { color: #ffffff; text-shadow: 0 0 4px #000000; }
#whiskermenu-button { border-radius: 50%; padding: 0 6px; }
"""


def t_win7(mode):
    win_theme("windows-7", "Windows 7", "Aero glass taskbar, round Start orb, blue light beams", mode,
              "Windows-7", "Windows-7", real("win7-harmony.jpg"), real("win7-harmony.jpg", 0.45), "Windows-7", "Windows-7",
              "", "start-here", panel=40, font="Sans 9", title_font="Sans 10",
              css_l=WIN7_BAR, css_d=WIN7_BAR, homemade_dark=True, accent="#3399ff")


def t_win10(mode):
    win_theme("windows-10", "Windows 10", "Flat Windows 10: square tiles, blue light window", mode,
              "Windows-10", "Windows-10-Dark", real("win10-hero.jpg"), real("win10-hero.jpg"), "Windows-10",
              "Windows-10-Dark", "", "start-here", panel=40, font="Sans 9", title_font="Sans 10",
              css_l=bar("#eeeeee", "#000000"), css_d=bar("#101010", "#ffffff"))


def t_win11(mode):
    win_theme("windows-11", "Windows 11", "Fluent: rounded windows, centered taskbar", mode,
              "Fluent-Light", "Fluent-Dark", real("win11-bloom.jpg"), real("win11-bloom-dark.jpg"), "Fluent-light", "Fluent-dark",
              "", "start-here", panel=44, font="Sans 10", title_font="Sans 10",
              css_l=bar("rgba(243,243,243,0.92)", "#000000"), css_d=bar("rgba(32,32,32,0.92)", "#ffffff"),
              after=lambda m: center_taskbar())


def t_beos(mode):
    win_theme("beos", "BeOS", "BeOS grey widgets, top bar, blue desktop", mode,
              "BeOS", "BeOS", gen("beos-light"), gen("beos-dark"), "Chicago95", "Chicago95",
              "Be", CHICAGO_START, panel=28, wm_l="Default", wm_d="Default", homemade_dark=True,
              accent="#ffcb00", after=lambda m: panel_top(),
              css_l=bar("#d8d8d8", "#000000", "#888888"), css_d=bar("#2a2a2a", "#eeeeee", "#000000"))


def palette_theme(tid, name, desc, mode, gtk_l, gtk_d, wall_l, wall_d, bar_l, bar_d, icons_l, icons_d,
                  homemade_light=False, light_css=""):
    css_l = bar(*bar_l) + (light_css if homemade_light else "")
    mac_theme(tid, name, desc, mode, gtk_l, gtk_d, wall_l, wall_d, icons_l=icons_l, icons_d=icons_d,
              css_l=css_l, css_d=bar(*bar_d), font="Inter 10")


def t_catppuccin(mode):
    palette_theme("catppuccin", "Catppuccin", "Soft pastel colours: Latte (light) and Mocha (dark)", mode,
                  "catppuccin-latte-mauve-standard+default", "catppuccin-mocha-mauve-standard+default",
                  gen("catppuccin-light"), gen("catppuccin-dark"), ("#e6e9ef", "#4c4f69"), ("#181825", "#cdd6f4"),
                  "Fluent-light", "Fluent-dark")


def t_nord(mode):
    palette_theme("nord", "Nord", "Arctic blue-grey: Nordic Polar (light) and Nordic (dark)", mode,
                  "Nordic-Polar", "Nordic",
                  scaled(os.path.join(SRC, "WhiteSur-wallpapers/Wallpaper-nord/WhiteSur-nord-light.png"),
                         "nord-light") if os.path.exists(os.path.join(SRC, "WhiteSur-wallpapers/Wallpaper-nord/WhiteSur-nord-light.png")) else gen("battery-light"),
                  scaled(os.path.join(SRC, "WhiteSur-wallpapers/Wallpaper-nord/WhiteSur-nord-dark.png"),
                         "nord-dark") if os.path.exists(os.path.join(SRC, "WhiteSur-wallpapers/Wallpaper-nord/WhiteSur-nord-dark.png")) else gen("battery-dark"),
                  ("#e5e9f0", "#2e3440"), ("#2e3440", "#eceff4"), "Fluent-light", "Fluent-dark")


ALUCARD = """@define-color theme_selected_bg_color #a3144d; @define-color selected_bg_color #a3144d;
.view:selected, row:selected, menuitem:hover { background-color: #a3144d; color: #fffbeb; }
window, .background { background-color: #fffbeb; color: #1f1f1f; }
.view, treeview, iconview, list, row, entry, .sidebar, placessidebar { background-color: #fffdf5; color: #1f1f1f; }
"""


def t_dracula(mode):
    palette_theme("dracula", "Dracula", "Dracula purple-pink dark, with an Alucard light side", mode,
                  "WhiteSur-Light-solid", "Dracula", gen("dracula-light"),
                  scaled(os.path.join(SRC, "dracula-wallpaper/first-collection/base.png"), "dracula-dark"),
                  ("#f5e9c9", "#1f1f1f"), ("#21222c", "#f8f8f2"), "WhiteSur-light", "Fluent-dark",
                  homemade_light=True, light_css=ALUCARD)


SYNTH_DARK = """window, .background { background-color: #1a0b2e; color: #f6e8ff; }
.view, treeview, iconview, list, row, entry, .sidebar, placessidebar { background-color: #241140; color: #f6e8ff; }
.view:selected, row:selected, menuitem:hover { background-color: #ff2ad4; color: #ffffff; }
headerbar, .titlebar, toolbar { background-color: #2b0f4c; background-image: none; color: #ffb3ec; }
"""
SYNTH_LIGHT = """window, .background { background-color: #fff3fb; color: #3d1f5c; }
.view, treeview, iconview, list, row, entry, .sidebar, placessidebar { background-color: #ffffff; color: #3d1f5c; }
.view:selected, row:selected, menuitem:hover { background-color: #c58cff; color: #ffffff; }
"""


def t_synthwave(mode):
    mac_theme("synthwave", "Synthwave", "Neon pink and purple, retro sunset grid", mode,
              "Fluent-Light", "Fluent-Dark", gen("synthwave-light"), gen("synthwave-dark"),
              icons_l="Fluent-light", icons_d="Fluent-dark", font="Inter 10",
              css_l=SYNTH_LIGHT + bar("rgba(255,214,240,0.9)", "#5c1f7a"),
              css_d=SYNTH_DARK + bar("rgba(26,4,51,0.92)", "#ff6ad5", "#ff2ad4"))


MATRIX_DARK = """* { font-family: Monospace; }
window, .background, headerbar, .titlebar, toolbar, menu, popover { background-color: #000000; background-image: none; color: #33ff66; }
.view, treeview, iconview, list, row, entry, .sidebar, placessidebar, textview text { background-color: #020a02; color: #33ff66; }
.view:selected, row:selected, menuitem:hover { background-color: #00aa33; color: #000000; }
label { color: inherit; }
.xfce4-panel.background { background-color: #000000; background-image: none; border-top: 1px solid #00aa33; }
.xfce4-panel.background label { color: #33ff66; }
"""
MATRIX_LIGHT = """* { font-family: Monospace; }
.view:selected, row:selected, menuitem:hover { background-color: #00aa33; color: #ffffff; }
.xfce4-panel.background { background-color: #e8ffe8; background-image: none; border-top: 1px solid #00aa33; }
.xfce4-panel.background label { color: #006622; }
"""


def t_matrix(mode):
    win_theme("matrix", "Matrix", "Black and green, monospace, digital rain", mode,
              "Adwaita", "Adwaita-dark", gen("matrix-light"), gen("matrix-dark"), "Mint-Y-Sand", "Mint-Y-Sand",
              "", "utilities-terminal", panel=28, font="Monospace 9", title_font="Monospace Bold 9",
              css_l=MATRIX_LIGHT, css_d=MATRIX_DARK, wm_l="Default", wm_d="Default")


def t_battery(mode):
    dark = mode == "dark"
    base("mint", mode)
    look(gtk="Mint-Y-Dark-Aqua" if dark else "Mint-Y-Aqua")
    compositor(False)
    x("xfwm4", "/general/box_move", "bool", "true")
    x("xfwm4", "/general/box_resize", "bool", "true")
    x("xsettings", "/Net/EnableEventSounds", "bool", "false")
    x("xsettings", "/Gtk/CursorBlink", "bool", "false")
    set_css("")
    finish("battery-saver", "Battery saver", "No animations, transparency or dock: fastest on this MacBook",
           mode, gen("battery-dark" if dark else "battery-light"))


HC_DARK = """window, .background, headerbar, .titlebar, toolbar, menu, popover { background-color: #000000; background-image: none; color: #ffffff; }
.view, treeview, iconview, list, row, entry, .sidebar, placessidebar, textview text { background-color: #000000; color: #ffffff; }
.view:selected, row:selected, menuitem:hover { background-color: #ffff00; color: #000000; }
button { border: 2px solid #ffffff; color: #ffffff; }
label { color: inherit; }
.xfce4-panel.background { background-color: #000000; background-image: none; border-top: 2px solid #ffffff; }
.xfce4-panel.background label { color: #ffffff; }
"""


def t_bigclear(mode):
    dark = mode == "dark"
    base("mint", mode)
    look(gtk="Adwaita-dark" if dark else "HighContrast", wm="Default", font="Sans 14",
         title_font="Sans Bold 14", cursor_size=48)
    panel_size(48, 32)
    set_css(HC_DARK if dark else "")
    finish("big-and-clear", "Big & clear", "Large text, icons and cursor with strong contrast", mode,
           gen("bigclear-dark" if dark else "bigclear-light"))


def t_ubuntu(mode):
    dark = mode == "dark"
    base("mint", mode)
    look(gtk="Ambiance" if dark else "Radiance", wm="Default", icons="Mint-Y-Orange",
         font="Sans 10", title_font="Sans Bold 10", buttons="left")
    panel_top()
    panel_size(26, 16)
    start_button("Applications", "start-here")
    css = bar("#3c3b37", "#dfdbd2") if dark else bar("#dfdbd2", "#3c3c3c", "#b5b1a8")
    set_css((dark_override("#f07746") if dark else "") + css)
    finish("ubuntu-10-04", "Ubuntu 10.04", "Radiance (light) and Ambiance (dark), aubergine and orange",
           mode, real("ubuntu-1004.jpg", 0.35) if dark else real("ubuntu-1004.jpg"))


THEMES = {"ubuntu-10-04": t_ubuntu,
    "mac-os-x-leopard": t_leopard, "windows-95": t_win95, "windows-xp": t_xp,
    "mac-os-9": t_macos9, "mac-os-x-jaguar": t_jaguar, "mac-os-x-snow-leopard": t_snowleopard,
    "macos-big-sur": t_bigsur, "windows-2000": t_win2000, "windows-7": t_win7, "windows-10": t_win10,
    "windows-11": t_win11, "beos": t_beos, "nextstep": t_next, "catppuccin": t_catppuccin, "nord": t_nord,
    "dracula": t_dracula, "synthwave": t_synthwave, "matrix": t_matrix, "battery-saver": t_battery,
    "big-and-clear": t_bigclear,
}

def retake(tid, mode):
    """Apply one side of an already built theme and retake its preview."""
    tt.apply_theme(tid, log=lambda s: None, mode=mode)
    tidy_windows()
    tt.run("thunar", "-q")  # the background Thunar would keep the old look
    time.sleep(1)
    subprocess.Popen(["thunar", HOME], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    tt.run("wmctrl", "-r", "Theme Toggle", "-t", "1")
    tt.take_preview(tid, delay=1, mode=mode)
    tidy_windows()
    log(f"preview {tid} ({mode})")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--retake"]:
        for arg in sys.argv[2:]:
            tid, mode = arg.rsplit(":", 1)
            retake(tid, mode)
        sys.exit(0)
    for tid in sys.argv[1:]:
        print("==", tid, flush=True)
        for m in ("light", "dark"):
            THEMES[tid](m)
