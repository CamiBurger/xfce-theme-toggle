#!/usr/bin/env python3
"""Theme Toggle — switch the whole XFCE desktop look between saved themes.

A theme is a folder in ~/.local/share/theme-toggle/themes/<id>/ holding theme.json (name, kind
(snapshot | stock-mint | custom), options) and one folder per variant, light/ and dark/, each with:
  preview.png  screenshot shown on the card
  xfconf/      the user's xsettings / xfwm4 / xfce4-panel / xfce4-desktop channel XML
  panel/       ~/.config/xfce4/panel (plugin settings, launchers)
  gtk.css      ~/.config/gtk-3.0/gtk.css (absent = none)
  plank.dconf, plank/, variant.json   Plank dock settings and whether the dock runs
Light/dark: every card has a Dark switch when the theme has a dark side. A dark side is either a
full snapshot in dark/ or "dark_options" in theme.json (GTK theme, icons, wallpaper ...) applied
on top of the light side. Older themes with their files directly in <id>/ still work as "light".

Kinds:
  snapshot    an exact copy of a desktop that was set up by hand ("macOS Lion clone")
  stock-mint  Linux Mint's shipped look: the user's overrides are removed, so the defaults in
              /usr/share/mint-artwork/xfce apply; optional custom wallpaper
  custom      a base theme plus chosen GTK theme / icons / cursor / font / wallpaper / buttons

Only the look changes: keyboard, mouse, power and app settings live in other channels and are
never touched. Before every switch the current state is saved to the hidden theme "_previous".

CLI (handy over ssh):  theme_toggle.py list | apply <id> [light|dark] |
                       save <id> <light|dark> <name> | preview <id> [light|dark]
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, ".local/share/theme-toggle")
THEMES = os.path.join(DATA, "themes")
STATE = os.path.join(DATA, "state.json")
XFCONF_DIR = os.path.join(HOME, ".config/xfce4/xfconf/xfce-perchannel-xml")
PANEL_DIR = os.path.join(HOME, ".config/xfce4/panel")
GTK_CSS = os.path.join(HOME, ".config/gtk-3.0/gtk.css")
PLANK_DIR = os.path.join(HOME, ".config/plank")
PLANK_AUTOSTART = os.path.join(HOME, ".config/autostart/plank.desktop")
CHANNELS = ["xsettings", "xfwm4", "xfce4-panel", "xfce4-desktop"]
MINT_DEFAULT_WALLPAPER = "/usr/share/backgrounds/linuxmint/default_background.jpg"
PREVIOUS = "_previous"
MODES = ("light", "dark")
VARIANT_ITEMS = ("xfconf", "panel", "gtk.css", "plank.dconf", "plank", "variant.json", "preview.png")


# ----------------------------------------------------------------------------- helpers
def run(*args, check=False):
    return subprocess.run(args, capture_output=True, text=True, check=check)


def spawn(*args):
    """Start a long-running desktop component fully detached from this process.
    A short-lived shell starts it in the background and exits at once, so the component is
    adopted by the system and never lingers as a zombie of Theme Toggle when it quits."""
    subprocess.run(["sh", "-c", '"$@" >/dev/null 2>&1 </dev/null &', "sh", *args],
                   start_new_session=True)


def running(name):
    """True if a live process with this name runs (zombies of already-quit programs don't count)."""
    for pid in run("pgrep", "-u", str(os.getuid()), "-x", name).stdout.split():
        try:
            with open(f"/proc/{pid}/stat") as f:
                state = f.read().rsplit(")", 1)[1].split()[0]
        except (OSError, IndexError):
            continue
        if state != "Z":
            return True
    return False


def wait_gone(name, timeout=8.0):
    end = time.time() + timeout
    while running(name) and time.time() < end:
        time.sleep(0.2)
    return not running(name)


def xfconf(channel, prop, kind, value):
    r = run("xfconf-query", "-c", channel, "-p", prop)
    if r.returncode == 0:
        run("xfconf-query", "-c", channel, "-p", prop, "-s", str(value))
    else:
        run("xfconf-query", "-c", channel, "-p", prop, "-n", "-t", kind, "-s", str(value))


def copy_tree(src, dst):
    if os.path.lexists(dst):
        shutil.rmtree(dst) if os.path.isdir(dst) and not os.path.islink(dst) else os.remove(dst)
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True)


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "theme"


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(**kw):
    st = load_state()
    st.update(kw)
    os.makedirs(DATA, exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(st, f, indent=2)


# ----------------------------------------------------------------------------- themes
def theme_dir(tid):
    return os.path.join(THEMES, tid)


def load_theme(tid):
    with open(os.path.join(theme_dir(tid), "theme.json")) as f:
        t = json.load(f)
    t["id"] = tid
    return t


def write_theme(tid, meta):
    os.makedirs(theme_dir(tid), exist_ok=True)
    meta = {k: v for k, v in meta.items() if k != "id"}
    with open(os.path.join(theme_dir(tid), "theme.json"), "w") as f:
        json.dump(meta, f, indent=2)


def list_themes():
    out = []
    if os.path.isdir(THEMES):
        for tid in os.listdir(THEMES):
            if tid.startswith("_"):
                continue
            try:
                out.append(load_theme(tid))
            except (OSError, ValueError):
                pass
    order = {"macos-lion": 0, "linux-mint": 1}
    out.sort(key=lambda t: (order.get(t["id"], 2), t.get("name", "").lower()))
    return out


def unique_id(name):
    base = slug(name)
    tid, n = base, 2
    while os.path.exists(theme_dir(tid)):
        tid, n = f"{base}-{n}", n + 1
    return tid


def variant_dir(tid, mode):
    """Folder holding the files of one side (light/dark) of a theme, or None if it has none.
    The dark side may be missing: it is then the light side plus dark_options."""
    d = theme_dir(tid)
    sub = os.path.join(d, mode)
    if os.path.isdir(os.path.join(sub, "xfconf")):
        return sub
    if mode == "light" and os.path.isdir(os.path.join(d, "xfconf")):
        return d  # theme saved before light/dark existed
    return None


def theme_modes(t):
    modes = ["light"]
    if t.get("dark_options") or variant_dir(t["id"], "dark"):
        modes.append("dark")
    return modes


def chosen_mode(t):
    m = load_state().get("modes", {}).get(t["id"], "light")
    return m if m in theme_modes(t) else "light"


def set_mode(tid, mode):
    st = load_state()
    modes = st.get("modes", {})
    modes[tid] = mode
    save_state(modes=modes)


def preview_path(tid, mode):
    p = os.path.join(theme_dir(tid), mode, "preview.png")
    if mode == "light" and not os.path.exists(p):
        old = os.path.join(theme_dir(tid), "preview.png")
        if os.path.exists(old):
            return old
    return p


def variant_plank(tid, mode, default=False):
    vd = variant_dir(tid, mode)
    try:
        with open(os.path.join(vd, "variant.json")) as f:
            return json.load(f).get("plank", default)
    except (OSError, ValueError, TypeError):
        return default


# ----------------------------------------------------------------------------- capture
def flush_xfconf():
    """xfconfd writes changes to disk lazily; stopping it makes it save everything now.
    It is restarted on demand over D-Bus by the next settings call."""
    run("pkill", "-TERM", "-u", str(os.getuid()), "-x", "xfconfd")
    wait_gone("xfconfd")
    run("xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName")  # wake it again


def capture_files(dest):
    """Copy the current look (xfconf channels, panel dir, gtk.css, Plank) into dest."""
    flush_xfconf()
    xdir = os.path.join(dest, "xfconf")
    copy_tree("/nonexistent", xdir)
    os.makedirs(xdir, exist_ok=True)
    for ch in CHANNELS:
        src = os.path.join(XFCONF_DIR, ch + ".xml")
        if os.path.exists(src):
            shutil.copy2(src, xdir)
    copy_tree(PANEL_DIR, os.path.join(dest, "panel"))
    css = os.path.join(dest, "gtk.css")
    if os.path.exists(css):
        os.remove(css)
    if os.path.exists(GTK_CSS):
        shutil.copy2(GTK_CSS, css)
    with open(os.path.join(dest, "plank.dconf"), "w") as f:
        f.write(run("dconf", "dump", "/net/launchpad/plank/").stdout)
    copy_tree(PLANK_DIR, os.path.join(dest, "plank"))
    # the dock belongs to the theme when it starts with the session; a dock that is merely
    # still running (left over from the previous theme, still quitting) does not count
    return os.path.exists(PLANK_AUTOSTART)


def save_snapshot(tid, name, description="", builtin=False, mode="light"):
    """Save the current desktop as the light or dark side of a theme (other side is kept)."""
    d = theme_dir(tid)
    dest = os.path.join(d, mode)
    os.makedirs(dest, exist_ok=True)
    plank = capture_files(dest)
    with open(os.path.join(dest, "variant.json"), "w") as f:
        json.dump({"plank": plank}, f)
    if mode == "light":  # drop files from before light/dark existed
        for item in VARIANT_ITEMS:
            if item != "preview.png":
                copy_tree("/nonexistent", os.path.join(d, item))
        old = os.path.join(d, "preview.png")
        if os.path.exists(old) and not os.path.exists(os.path.join(dest, "preview.png")):
            shutil.move(old, os.path.join(dest, "preview.png"))
    try:
        meta = load_theme(tid)
    except (OSError, ValueError):
        meta = {}
    meta.update({"name": name, "kind": "snapshot",
                 "description": description or meta.get("description") or "Saved from your desktop",
                 "builtin": builtin or meta.get("builtin", False)})
    meta.setdefault("plank", plank)
    write_theme(tid, meta)
    return tid


def take_preview(tid, delay=2.0, mode=None):
    time.sleep(delay)
    if mode is None:
        st = load_state()
        mode = st.get("active_mode", "light") if st.get("active") == tid else "light"
    out = os.path.join(theme_dir(tid), mode, "preview.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run("xfce4-screenshooter", "-f", "-s", out)
    return os.path.exists(out)


# ----------------------------------------------------------------------------- apply
def stop_desktop():
    run("xfce4-panel", "--quit")
    run("pkill", "-u", str(os.getuid()), "-x", "plank")
    wait_gone("xfce4-panel")
    # xfconfd keeps settings in memory and would overwrite our files: stop it (it restarts
    # on demand over D-Bus, reading the new files)
    run("pkill", "-TERM", "-u", str(os.getuid()), "-x", "xfconfd")
    wait_gone("xfconfd")


def start_desktop(plank):
    spawn("xfsettingsd", "--replace")
    spawn("xfwm4", "--replace")
    run("xfdesktop", "--quit")
    wait_gone("xfdesktop", 4)
    spawn("xfdesktop")
    time.sleep(1)
    spawn("xfce4-panel")
    if plank:
        time.sleep(1.5)
        spawn("plank")


def set_plank_autostart(enabled):
    if enabled:
        os.makedirs(os.path.dirname(PLANK_AUTOSTART), exist_ok=True)
        with open(PLANK_AUTOSTART, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Plank\nComment=Dock\n"
                    "Exec=plank\nIcon=plank\nX-GNOME-Autostart-enabled=true\n")
    elif os.path.exists(PLANK_AUTOSTART):
        os.remove(PLANK_AUTOSTART)


def put_files(src_dir, plank):
    """Install a snapshot's files; a missing piece means 'use the system default'."""
    for ch in CHANNELS:
        user = os.path.join(XFCONF_DIR, ch + ".xml")
        snap = os.path.join(src_dir, "xfconf", ch + ".xml") if src_dir else ""
        if snap and os.path.exists(snap):
            shutil.copy2(snap, user)
        elif os.path.exists(user):
            os.remove(user)
    copy_tree(os.path.join(src_dir, "panel") if src_dir else "/nonexistent", PANEL_DIR)
    css = os.path.join(src_dir, "gtk.css") if src_dir else ""
    if css and os.path.exists(css):
        os.makedirs(os.path.dirname(GTK_CSS), exist_ok=True)
        shutil.copy2(css, GTK_CSS)
    elif os.path.exists(GTK_CSS):
        os.remove(GTK_CSS)
    run("dconf", "reset", "-f", "/net/launchpad/plank/")
    dump = os.path.join(src_dir, "plank.dconf") if src_dir else ""
    if dump and os.path.exists(dump):
        subprocess.run(["dconf", "load", "/net/launchpad/plank/"], input=open(dump).read(),
                       text=True, capture_output=True)
    copy_tree(os.path.join(src_dir, "plank") if src_dir else "/nonexistent", PLANK_DIR)
    set_plank_autostart(plank)


def monitors():
    names = re.findall(r"^(\S+) connected", run("xrandr").stdout, re.M)
    return names or ["0"]


def set_wallpaper(path):
    if not path or not os.path.exists(path):
        return
    props = [p for p in run("xfconf-query", "-c", "xfce4-desktop", "-l").stdout.split()
             if p.endswith("/last-image")]
    for mon in monitors():
        for ws in range(4):
            p = f"/backdrop/screen0/monitor{mon}/workspace{ws}/last-image"
            if p not in props:
                props.append(p)
    for p in props:
        xfconf("xfce4-desktop", p, "string", path)
        xfconf("xfce4-desktop", p.replace("last-image", "image-style"), "int", 5)


def snapshot_wallpaper(src_dir):
    """The wallpaper a snapshot was saved with. Its xfce4-desktop.xml names the monitor of the
    machine it was saved on (e.g. LVDS-1), so on other screens it has to be set again."""
    xml = os.path.join(src_dir, "xfconf", "xfce4-desktop.xml") if src_dir else ""
    if not xml or not os.path.exists(xml):
        return None
    with open(xml, errors="replace") as f:
        m = re.search(r'name="last-image" type="string" value="([^"]*)"', f.read())
    return html.unescape(m.group(1)) if m else None


def apply_overrides(o):
    if o.get("gtk_theme"):
        xfconf("xsettings", "/Net/ThemeName", "string", o["gtk_theme"])
        xfconf("xfwm4", "/general/theme", "string", o.get("wm_theme") or o["gtk_theme"])
    if o.get("icon_theme"):
        xfconf("xsettings", "/Net/IconThemeName", "string", o["icon_theme"])
    if o.get("cursor_theme"):
        xfconf("xsettings", "/Gtk/CursorThemeName", "string", o["cursor_theme"])
    if o.get("font"):
        xfconf("xsettings", "/Gtk/FontName", "string", o["font"])
    if o.get("buttons") == "left":
        xfconf("xfwm4", "/general/button_layout", "string", "CHM|")
    elif o.get("buttons") == "right":
        xfconf("xfwm4", "/general/button_layout", "string", "O|HMC")
    if o.get("wm_theme") and not o.get("gtk_theme"):
        xfconf("xfwm4", "/general/theme", "string", o["wm_theme"])


LIGHT_BROWSER = "chromium-browser.desktop"
HEAVY_BROWSERS = ("firefox",)


def pin_light_browser():
    """Make every pinned browser the light one (Chromium): panel launchers and menu favourites.
    Stock Mint defaults pin Firefox, so this runs after every theme switch."""
    import glob
    src = next((p for p in (os.path.join(HOME, ".local/share/applications", LIGHT_BROWSER),
                            os.path.join("/usr/share/applications", LIGHT_BROWSER))
                if os.path.exists(p)), None)
    if not src:
        return
    pattern = os.path.join(HOME, ".config/xfce4/panel/launcher-*/*.desktop")
    for _ in range(12):  # stock Mint creates its launcher files when the panel first starts
        if glob.glob(pattern):
            break
        time.sleep(0.5)
    changed = False
    for f in glob.glob(pattern):
        with open(f, errors="replace") as fh:
            text = fh.read()
        if any(re.search(r"^Exec=\S*" + b, text, re.M) for b in HEAVY_BROWSERS):
            shutil.copyfile(src, f)
            changed = True
    for line in run("xfconf-query", "-c", "xfce4-panel", "-lv").stdout.splitlines():
        parts = line.split()
        if len(parts) != 2 or parts[1] != "whiskermenu" or parts[0].count("/") != 2:
            continue
        prop = parts[0] + "/favorites"
        r = run("xfconf-query", "-c", "xfce4-panel", "-p", prop)
        favs = [l.strip() for l in r.stdout.splitlines()[2:] if l.strip()] if r.returncode == 0 else []
        if not favs:  # nothing saved: the menu falls back to the defaults in whiskermenu-1.rc
            for d in os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":"):
                rc = os.path.join(d, "xfce4/panel/whiskermenu-1.rc")
                if os.path.exists(rc):
                    m = re.search(r"^favorites=(.*)$", open(rc).read(), re.M)
                    if m:
                        favs = [x for x in m.group(1).split(",") if x]
                        break
        new = []
        for x in favs:
            x = LIGHT_BROWSER if any(x.startswith(b) for b in HEAVY_BROWSERS) else x
            if x not in new:
                new.append(x)
        if new and (new != favs or r.returncode != 0):
            run("xfconf-query", "-c", "xfce4-panel", "-p", prop, "-r")
            args = ["xfconf-query", "-c", "xfce4-panel", "-p", prop, "-n", "--force-array"]
            for x in new:
                args += ["-t", "string", "-s", x]
            run(*args)
            changed = True
    if changed:
        run("xfce4-panel", "-r")


def apply_theme(tid, log=print, mode=None):
    t = load_theme(tid)
    mode = mode or chosen_mode(t)
    if mode not in theme_modes(t):
        mode = "light"
    if tid != PREVIOUS:
        log("Saving current desktop (undo point)…")
        save_snapshot(PREVIOUS, "Previous desktop", "Automatic undo point")
    kind = t.get("kind", "snapshot")
    if kind == "custom":
        base = load_theme(t["base"])
        base_kind, src = base.get("kind"), variant_dir(t["base"], "light")
        plank = t.get("plank", base.get("plank", False))
    else:
        own = variant_dir(tid, mode)
        src = own or variant_dir(tid, "light")
        base_kind = kind
        plank = variant_plank(tid, mode if own else "light", t.get("plank", False))
    full_dark = mode == "dark" and variant_dir(tid, "dark") is not None
    log("Stopping panel and dock…")
    stop_desktop()
    log("Switching files…")
    put_files(None if base_kind == "stock-mint" else src, plank)
    log("Starting desktop…")
    start_desktop(plank)
    time.sleep(2)
    if not plank:  # a dock left over from the previous theme can still be quitting
        run("pkill", "-u", str(os.getuid()), "-x", "plank")
        wait_gone("plank", 4)
    if kind == "custom":
        apply_overrides(t.get("options", {}))
    wp = t.get("wallpaper") or (t.get("options", {}).get("wallpaper"))
    if mode == "dark" and not full_dark:
        dark = t.get("dark_options", {})
        apply_overrides(dark)
        wp = dark.get("wallpaper") or wp
    if full_dark:
        wp = None  # the dark snapshot carries its own wallpaper
    if not wp and base_kind != "stock-mint":
        wp = snapshot_wallpaper(src)  # set it for this machine's monitors too
    set_wallpaper(wp)
    pin_light_browser()
    save_state(active=tid, active_mode=mode)
    set_mode(tid, mode)
    log("Done.")


# ----------------------------------------------------------------------------- setup
def ensure_builtin_mint():
    tid = "linux-mint"
    if not os.path.exists(os.path.join(theme_dir(tid), "theme.json")):
        write_theme(tid, {"name": "Linux Mint", "kind": "stock-mint", "plank": False,
                          "description": "Stock Linux Mint Xfce look", "builtin": True,
                          "wallpaper": ""})


def installed_themes(kind):
    """GTK themes (with gtk-3.0), icon themes, or cursor themes available to the user."""
    roots = {"gtk": [os.path.join(HOME, ".themes"), os.path.join(HOME, ".local/share/themes"),
                     "/usr/share/themes"],
             "icons": [os.path.join(HOME, ".local/share/icons"), os.path.join(HOME, ".icons"),
                       "/usr/share/icons"]}["gtk" if kind == "gtk" else "icons"]
    names = set()
    for r in roots:
        if not os.path.isdir(r):
            continue
        for n in os.listdir(r):
            p = os.path.join(r, n)
            if kind == "gtk" and os.path.isdir(os.path.join(p, "gtk-3.0")):
                names.add(n)
            elif kind == "cursor" and os.path.isdir(os.path.join(p, "cursors")):
                names.add(n)
            elif kind == "icons" and os.path.exists(os.path.join(p, "index.theme")) \
                    and not os.path.isdir(os.path.join(p, "cursors")) and n != "default":
                names.add(n)
    return sorted(names, key=str.lower)


# ============================================================================= GUI
def gui():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib, GdkPixbuf, Pango

    ensure_builtin_mint()

    class App(Gtk.Window):
        def __init__(self):
            super().__init__(title="Theme Toggle")
            self.set_default_size(760, 560)
            self.set_icon_name("preferences-desktop-theme")
            hb = Gtk.HeaderBar(show_close_button=True, title="Theme Toggle",
                               subtitle="Switch your whole desktop look")
            self.set_titlebar(hb)
            add = Gtk.MenuButton()
            add.add(Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.BUTTON))
            add.set_tooltip_text("Add a theme")
            menu = Gtk.Menu()
            for label, cb in (("Save current desktop as a theme…", self.on_save_current),
                              ("Create a custom theme…", self.on_custom)):
                mi = Gtk.MenuItem(label=label)
                mi.connect("activate", cb)
                menu.append(mi)
            menu.show_all()
            add.set_popup(menu)
            hb.pack_start(add)

            self.overlay = Gtk.Overlay()
            self.add(self.overlay)
            sw = Gtk.ScrolledWindow()
            self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                                    max_children_per_line=2, min_children_per_line=1,
                                    column_spacing=14, row_spacing=14, homogeneous=True,
                                    valign=Gtk.Align.START)
            self.flow.set_property("margin_start", 16)
            self.flow.set_property("margin_end", 16)
            self.flow.set_property("margin_bottom", 16)
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.current_head = self.heading("Current theme")
            self.current_box = Gtk.Box()
            for m in ("margin_start", "margin_end"):
                self.current_box.set_property(m, 16)
            self.others_head = self.heading("All themes")
            page.pack_start(self.current_head, False, False, 0)
            page.pack_start(self.current_box, False, False, 0)
            page.pack_start(self.others_head, False, False, 0)
            page.pack_start(self.flow, False, False, 0)
            sw.add(page)
            self.overlay.add(sw)

            self.busy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                                halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
            self.busy.get_style_context().add_class("osd")
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                self.busy.set_property(m, 24)
            self.spinner = Gtk.Spinner()
            self.busy_label = Gtk.Label(label="Applying…")
            self.busy.pack_start(self.spinner, False, False, 0)
            self.busy.pack_start(self.busy_label, False, False, 0)
            self.overlay.add_overlay(self.busy)
            self.show_all()
            self.busy.hide()
            self.refresh()

        # ------------------------------------------------------------- cards
        def heading(self, text):
            lbl = Gtk.Label(xalign=0)
            lbl.set_markup(f"<span size='large' weight='bold'>{text}</span>")
            for m, v in (("margin_top", 14), ("margin_start", 18)):
                lbl.set_property(m, v)
            return lbl

        def refresh(self):
            for c in self.flow.get_children():
                self.flow.remove(c)
            for c in self.current_box.get_children():
                self.current_box.remove(c)
            active = load_state().get("active")
            current = None
            for t in list_themes():
                if t["id"] == active:
                    current = t
                else:
                    self.flow.add(self.card(t, chosen_mode(t), False))
            if current:
                self.current_box.pack_start(self.current_card(current), True, True, 0)
            self.current_head.set_visible(current is not None)
            self.current_box.set_visible(current is not None)
            self.current_box.show_all()
            self.flow.show_all()

        def preview_image(self, t, mode, w, h):
            prev = preview_path(t["id"], mode)
            if not os.path.exists(prev):
                prev = preview_path(t["id"], "light")
            if os.path.exists(prev):
                return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(prev, w, h, True))
            img = Gtk.Image.new_from_icon_name("preferences-desktop-theme", Gtk.IconSize.DIALOG)
            img.set_size_request(w, h)
            return img

        def current_card(self, t):
            """The theme in use, shown on its own above the list."""
            mode = load_state().get("active_mode", "light")
            frame = Gtk.Frame()
            box = Gtk.Box(spacing=18)
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                box.set_property(m, 12)
            frame.add(box)
            box.pack_start(self.preview_image(t, mode, 400, 250), False, False, 0)
            side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, valign=Gtk.Align.CENTER)
            name = Gtk.Label(xalign=0)
            name.set_markup(f"<span size='x-large' weight='bold'>"
                            f"{GLib.markup_escape_text(t.get('name', t['id']))}</span>")
            side.pack_start(name, False, False, 0)
            sub = Gtk.Label(xalign=0, label=("Dark" if mode == "dark" else "Light") + " version")
            sub.get_style_context().add_class("dim-label")
            side.pack_start(sub, False, False, 0)
            desc = Gtk.Label(label=t.get("description", ""), xalign=0, wrap=True, max_width_chars=40)
            side.pack_start(desc, False, False, 0)
            side.pack_start(self.controls(t, mode, True, current=True), False, False, 0)
            box.pack_start(side, True, True, 0)
            return frame

        def card(self, t, mode, is_active):
            frame = Gtk.Frame()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                box.set_property(m, 10)
            frame.add(box)
            box.pack_start(self.preview_image(t, mode, 320, 200), False, False, 0)
            title = Gtk.Box(spacing=8)
            name = Gtk.Label(xalign=0)
            name.set_markup(f"<b>{GLib.markup_escape_text(t.get('name', t['id']))}</b>")
            title.pack_start(name, False, False, 0)
            if is_active:
                badge = Gtk.Label(label="● Active")
                badge.get_style_context().add_class("dim-label")
                title.pack_start(badge, False, False, 0)
            box.pack_start(title, False, False, 0)
            desc = Gtk.Label(label=t.get("description", ""), xalign=0)
            desc.set_ellipsize(Pango.EllipsizeMode.END)
            desc.get_style_context().add_class("dim-label")
            box.pack_start(desc, False, False, 0)
            box.pack_start(self.controls(t, mode, is_active), False, False, 0)
            return frame

        def controls(self, t, mode, is_active, current=False):
            row = Gtk.Box(spacing=6)
            apply_btn = Gtk.Button(label="Reapply" if is_active else "Apply")
            apply_btn.get_style_context().add_class("suggested-action")
            apply_btn.connect("clicked", lambda *_: self.apply(t["id"], mode))
            row.pack_start(apply_btn, False, False, 0)
            if "dark" in theme_modes(t):
                sw = Gtk.Switch(active=mode == "dark", valign=Gtk.Align.CENTER)
                sw.set_tooltip_text("Light or dark version of this theme")
                sw.connect("notify::active", lambda w, _p: self.flip(t, w.get_active()))
                lbl = Gtk.Label(label="Dark")
                row.pack_start(Gtk.Label(label="  "), False, False, 0)
                row.pack_start(lbl, False, False, 0)
                row.pack_start(sw, False, False, 0)
            if t.get("kind") == "stock-mint":
                wp = t.get("wallpaper") or ""
                wb = Gtk.Button(label="Wallpaper: " + (os.path.basename(wp) if wp else "Mint default"))
                wb.set_tooltip_text("Pick the wallpaper used with this theme")
                wb.connect("clicked", lambda *_: self.pick_wallpaper(t))
                row.pack_start(wb, False, False, 0)
            if not t.get("builtin") and not current:
                db = Gtk.Button.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
                db.set_tooltip_text("Delete this theme")
                db.connect("clicked", lambda *_: self.delete(t))
                row.pack_end(db, False, False, 0)
            if t.get("kind") == "snapshot" or t.get("builtin"):
                pbtn = Gtk.Button.new_from_icon_name("camera-photo-symbolic", Gtk.IconSize.BUTTON)
                pbtn.set_tooltip_text("Retake preview (only when this theme is active)")
                pbtn.set_sensitive(is_active)
                pbtn.connect("clicked", lambda *_: self.retake_preview(t["id"], mode))
                row.pack_end(pbtn, False, False, 0)
            return row

        # ------------------------------------------------------------- actions
        def work(self, label, fn, done=None):
            self.busy_label.set_text(label)
            self.busy.show()
            self.spinner.start()
            self.set_sensitive(False)

            def bg():
                err = None
                try:
                    fn()
                except Exception as e:  # show any failure to the user
                    err = e
                GLib.idle_add(finish, err)

            def finish(err):
                self.spinner.stop()
                self.busy.hide()
                self.set_sensitive(True)
                self.refresh()
                if err:
                    self.message(f"Something went wrong:\n{err}", Gtk.MessageType.ERROR)
                elif done:
                    done()
                return False

            threading.Thread(target=bg, daemon=True).start()

        def hidden_preview(self, tid, mode=None):
            """Screenshot the desktop with this window out of the way."""
            GLib.idle_add(self.iconify)
            take_preview(tid, delay=2.5, mode=mode)
            GLib.idle_add(self.deiconify)
            GLib.idle_add(self.present)

        def apply(self, tid, mode=None):
            def fn():
                apply_theme(tid, log=lambda s: GLib.idle_add(self.busy_label.set_text, s), mode=mode)
                m = load_state().get("active_mode", "light")
                if not os.path.exists(preview_path(tid, m)):
                    self.hidden_preview(tid, m)
            self.work("Applying…", fn)

        def flip(self, t, dark):
            """Dark switch: on the active theme switch the desktop now, otherwise just remember."""
            mode = "dark" if dark else "light"
            set_mode(t["id"], mode)
            if load_state().get("active") == t["id"]:
                GLib.idle_add(lambda: self.apply(t["id"], mode) and False)
            else:
                GLib.idle_add(lambda: self.refresh() and False)

        def retake_preview(self, tid, mode=None):
            self.work("Taking preview…", lambda: self.hidden_preview(tid, mode))

        def pick_wallpaper(self, t):
            dlg = Gtk.FileChooserDialog(title="Choose a wallpaper", transient_for=self,
                                        action=Gtk.FileChooserAction.OPEN)
            dlg.add_buttons("Use Mint default", 1, "Cancel", Gtk.ResponseType.CANCEL,
                            "Choose", Gtk.ResponseType.OK)
            flt = Gtk.FileFilter()
            flt.set_name("Images")
            flt.add_mime_type("image/*")
            dlg.add_filter(flt)
            pics = os.path.join(HOME, "Pictures")
            if os.path.isdir(pics):
                dlg.set_current_folder(pics)
            r = dlg.run()
            path = dlg.get_filename()
            dlg.destroy()
            if r == Gtk.ResponseType.OK and path:
                t["wallpaper"] = path
            elif r == 1:
                t["wallpaper"] = ""
            else:
                return
            write_theme(t["id"], t)
            if load_state().get("active") == t["id"]:
                if t["wallpaper"]:
                    set_wallpaper(t["wallpaper"])
                else:
                    self.apply(t["id"])
                    return
            self.refresh()

        def delete(self, t):
            d = Gtk.MessageDialog(transient_for=self, message_type=Gtk.MessageType.QUESTION,
                                  buttons=Gtk.ButtonsType.YES_NO,
                                  text=f"Delete the theme “{t.get('name')}”?")
            d.format_secondary_text("This only removes the saved theme, not your current desktop.")
            r = d.run()
            d.destroy()
            if r == Gtk.ResponseType.YES:
                shutil.rmtree(theme_dir(t["id"]), ignore_errors=True)
                self.refresh()

        def ask_name(self, title, default=""):
            d = Gtk.Dialog(title=title, transient_for=self, modal=True)
            d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
            d.set_default_response(Gtk.ResponseType.OK)
            e = Gtk.Entry(text=default, activates_default=True)
            box = d.get_content_area()
            box.set_spacing(8)
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                box.set_property(m, 12)
            box.add(Gtk.Label(label="Theme name:", xalign=0))
            box.add(e)
            d.show_all()
            r = d.run()
            name = e.get_text().strip()
            d.destroy()
            return name if r == Gtk.ResponseType.OK and name else None

        def on_save_current(self, *_):
            d = Gtk.Dialog(title="Save current desktop", transient_for=self, modal=True)
            d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
            d.set_default_response(Gtk.ResponseType.OK)
            grid = Gtk.Grid(column_spacing=12, row_spacing=8)
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                grid.set_property(m, 14)
            d.get_content_area().add(grid)
            target = Gtk.ComboBoxText()
            target.append("new", "A new theme")
            for t in list_themes():
                if t.get("kind") == "snapshot":
                    target.append(t["id"], f"{t['name']} (replace one side)")
            target.set_active_id("new")
            name_e = Gtk.Entry(placeholder_text="My theme", activates_default=True)
            mode_c = Gtk.ComboBoxText()
            mode_c.append("light", "Light version")
            mode_c.append("dark", "Dark version")
            mode_c.set_active_id("light")
            target.connect("changed", lambda c: name_e.set_sensitive(c.get_active_id() == "new"))
            for i, (label, w) in enumerate((("Save into", target), ("Name", name_e),
                                            ("Save as the", mode_c))):
                grid.attach(Gtk.Label(label=label, xalign=1), 0, i, 1, 1)
                w.set_hexpand(True)
                grid.attach(w, 1, i, 1, 1)
            hint = Gtk.Label(xalign=0, wrap=True, max_width_chars=48)
            hint.set_markup("<small>Save a light and a dark version into the same theme to get "
                            "its Dark switch.</small>")
            grid.attach(hint, 0, 3, 2, 1)
            d.show_all()
            r = d.run()
            tgt, mode = target.get_active_id(), mode_c.get_active_id()
            name = name_e.get_text().strip()
            d.destroy()
            if r != Gtk.ResponseType.OK or (tgt == "new" and not name):
                return
            if tgt == "new":
                tid, desc = unique_id(name), ""
            else:
                old = load_theme(tgt)
                tid, name, desc = tgt, old["name"], old.get("description", "")

            def fn():
                save_snapshot(tid, name, desc, mode=mode)
                save_state(active=tid, active_mode=mode)
                set_mode(tid, mode)
                self.hidden_preview(tid, mode)
            self.work("Saving…", fn)

        def on_custom(self, *_):
            d = Gtk.Dialog(title="Create a custom theme", transient_for=self, modal=True)
            d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Create", Gtk.ResponseType.OK)
            grid = Gtk.Grid(column_spacing=12, row_spacing=8)
            for m in ("margin_top", "margin_bottom", "margin_start", "margin_end"):
                grid.set_property(m, 14)
            d.get_content_area().add(grid)
            cur = {k: run("xfconf-query", "-c", "xsettings", "-p", p).stdout.strip() for k, p in
                   (("gtk", "/Net/ThemeName"), ("icons", "/Net/IconThemeName"),
                    ("cursor", "/Gtk/CursorThemeName"), ("font", "/Gtk/FontName"))}

            def combo(items, current):
                c = Gtk.ComboBoxText()
                for i in items:
                    c.append(i, i)
                if current in items:
                    c.set_active_id(current)
                elif items:
                    c.set_active(0)
                return c

            name_e = Gtk.Entry(placeholder_text="My theme")
            bases = [t for t in list_themes() if t.get("kind") != "custom"]
            base_c = Gtk.ComboBoxText()
            for t in bases:
                base_c.append(t["id"], t["name"])
            base_c.set_active(0)
            gtk_c = combo(installed_themes("gtk"), cur["gtk"])
            icon_c = combo(installed_themes("icons"), cur["icons"])
            cur_c = combo(installed_themes("cursor"), cur["cursor"])
            font_b = Gtk.FontButton(font=cur["font"] or "Sans 10")
            wall_b = Gtk.FileChooserButton(title="Wallpaper", action=Gtk.FileChooserAction.OPEN)
            flt = Gtk.FileFilter()
            flt.add_mime_type("image/*")
            wall_b.set_filter(flt)
            btn_c = Gtk.ComboBoxText()
            btn_c.append("left", "Left (macOS)")
            btn_c.append("right", "Right (Windows / Mint)")
            btn_c.set_active_id("left")
            dark_c = Gtk.ComboBoxText()
            dark_c.append("", "No dark version")
            for n in installed_themes("gtk"):
                dark_c.append(n, n)
            dark_c.set_active_id("")
            rows = [("Name", name_e), ("Layout from", base_c), ("Window style", gtk_c),
                    ("Dark window style", dark_c),
                    ("Icons", icon_c), ("Cursor", cur_c), ("Font", font_b),
                    ("Wallpaper", wall_b), ("Window buttons", btn_c)]
            for i, (label, w) in enumerate(rows):
                grid.attach(Gtk.Label(label=label, xalign=1), 0, i, 1, 1)
                w.set_hexpand(True)
                grid.attach(w, 1, i, 1, 1)
            hint = Gtk.Label(xalign=0, wrap=True, max_width_chars=50)
            hint.set_markup("<small>“Layout from” picks the panel and dock: the Lion theme gives "
                            "the top bar and dock, Linux Mint gives the bottom panel.</small>")
            grid.attach(hint, 0, len(rows), 2, 1)
            d.show_all()
            r = d.run()
            name = name_e.get_text().strip() or "Custom theme"
            opts = {"gtk_theme": gtk_c.get_active_id(), "icon_theme": icon_c.get_active_id(),
                    "cursor_theme": cur_c.get_active_id(), "font": font_b.get_font(),
                    "wallpaper": wall_b.get_filename() or "", "buttons": btn_c.get_active_id()}
            base = base_c.get_active_id()
            dark = dark_c.get_active_id()
            d.destroy()
            if r != Gtk.ResponseType.OK or not base:
                return
            tid = unique_id(name)
            meta = {"name": name, "kind": "custom", "base": base, "options": opts,
                    "plank": load_theme(base).get("plank", False),
                    "description": f"Custom, based on {load_theme(base)['name']}"}
            if dark:
                meta["dark_options"] = {"gtk_theme": dark}
            write_theme(tid, meta)
            self.apply(tid)

        def message(self, text, kind=Gtk.MessageType.INFO):
            d = Gtk.MessageDialog(transient_for=self, message_type=kind,
                                  buttons=Gtk.ButtonsType.OK, text=text)
            d.run()
            d.destroy()

    win = App()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()


# ============================================================================= CLI
def main(argv):
    if len(argv) < 2:
        return gui()
    cmd = argv[1]
    ensure_builtin_mint()
    if cmd == "list":
        active = load_state().get("active")
        amode = load_state().get("active_mode", "light")
        for t in list_themes():
            on = f" ({amode})" if t["id"] == active else ""
            print(("* " if t["id"] == active else "  ") + f"{t['id']:<20} {t.get('name')}  "
                  f"[{t.get('kind')}; {'/'.join(theme_modes(t))}]{on}")
    elif cmd == "apply" and len(argv) in (3, 4):
        mode = argv[3] if len(argv) == 4 else None
        apply_theme(argv[2], mode=mode)
        m = load_state().get("active_mode", "light")
        if not os.path.exists(preview_path(argv[2], m)):
            take_preview(argv[2], delay=3, mode=m)
    elif cmd == "save" and len(argv) >= 5 and argv[3] in MODES:
        save_snapshot(argv[2], " ".join(argv[4:]), builtin=argv[2] in ("macos-lion",), mode=argv[3])
        save_state(active=argv[2], active_mode=argv[3])
        set_mode(argv[2], argv[3])
    elif cmd == "preview" and len(argv) in (3, 4):
        take_preview(argv[2], delay=1, mode=argv[3] if len(argv) == 4 else None)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
