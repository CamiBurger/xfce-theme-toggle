#!/usr/bin/env bash
# install.sh — install Theme Toggle and its 23 desktop themes for the current user.
#
#   ./install.sh                       download the themes, icons and wallpapers from their
#                                      upstream projects (needs internet, ~800 MB of git clones)
#   ./install.sh --assets FILE.tar.gz  use a ready-made assets archive instead (offline)
#
# Options:
#   --cache DIR       where upstream sources are downloaded (default ~/.cache/theme-toggle-src)
#   --no-apt          do not offer to install missing apt packages
#   --apply ID [MODE] switch to a theme when done (MODE light or dark), e.g. --apply macos-lion
#   --previews        take a preview picture of every theme side when done (about 15 minutes;
#                     the desktop flickers through all themes, then returns to the current one)
#
# Everything goes into your home folder. sudo is used only for "apt install", and only after
# you say yes. Run it as yourself, inside or outside the desktop session.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASSETS="" CACHE="$HOME/.cache/theme-toggle-src" APT=1 APPLY="" APPLY_MODE="" PREVIEWS=0
while [ $# -gt 0 ]; do
  case "$1" in
    --assets) ASSETS="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"; shift 2 ;;
    --cache) CACHE="$2"; shift 2 ;;
    --no-apt) APT=0; shift ;;
    --apply) APPLY="$2"; shift 2
             if [ "${1:-}" = light ] || [ "${1:-}" = dark ]; then APPLY_MODE="$1"; shift; fi ;;
    --previews) PREVIEWS=1; shift ;;
    -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
done
[ "$(id -u)" -ne 0 ] || { echo "Run this as your normal user, not root." >&2; exit 1; }

APP="$HOME/.local/share/theme-toggle"
T="$HOME/.themes" I="$HOME/.local/share/icons"
LOG="$APP/installed.txt"
say() { printf '\n== %s\n' "$*"; }
note() { mkdir -p "$APP"; printf '%s  %s\n' "$(date +%F)" "$*" >> "$LOG"; }

# ----------------------------------------------------------------------------- apt packages
PKGS="python3 python3-gi gir1.2-gtk-3.0 python3-cairo dconf-cli x11-xserver-utils wmctrl
      xfce4-whiskermenu-plugin xfce4-screenshooter xfce4-windowck-plugin plank fonts-inter
      chromium mugshot"
[ -n "$ASSETS" ] || PKGS="$PKGS git curl unzip sassc libglib2.0-dev-bin libxml2-utils"
if [ "$APT" = 1 ] && command -v dpkg-query >/dev/null; then
  missing=""
  for p in $PKGS; do
    dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || missing="$missing $p"
  done
  if [ -n "$missing" ]; then
    say "Missing packages:$missing"
    read -r -p "Install them now with 'sudo apt install'? [y/N] " ans
    if [ "${ans:-n}" = y ] || [ "${ans:-n}" = Y ]; then
      sudo apt-get update && sudo apt-get install -y $missing
      note "apt:$missing"
    else
      echo "Skipped. Themes that need them (the dock, the window title, Chromium) may not work."
    fi
  fi
fi

# ----------------------------------------------------------------------------- themes, icons, wallpapers
if [ -n "$ASSETS" ]; then
  say "Unpacking $(basename "$ASSETS") into your home folder"
  tar -xzf "$ASSETS" -C "$HOME"
  note "assets: $(basename "$ASSETS") unpacked into ~ (themes, icons, fonts, wallpapers, previews)"
else
  say "Downloading themes and icons into $CACHE"
  mkdir -p "$CACHE" "$T" "$I"
  # name  url  commit (the versions these themes were made with)
  while read -r name url sha; do
    case "$name" in ''|\#*) continue ;; esac
    d="$CACHE/$name"
    if [ "$(git -C "$d" rev-parse HEAD 2>/dev/null || true)" != "$sha" ]; then
      echo "   $name"
      rm -rf "$d"; git init -q "$d"; git -C "$d" remote add origin "$url"
      { git -C "$d" fetch -q --depth 1 origin "$sha" && git -C "$d" checkout -q FETCH_HEAD; } \
        || echo "   could not download $name ($url)"
    fi
  done < "$HERE/sources.txt"

  say "Installing themes and icons"
  S="$CACHE"
  # copy a theme folder out of the cache (copying its contents, so a cache entry that is a
  # symlink is read through and never written to)
  cp_theme() { if [ -d "$1" ]; then rm -rf "$2"; mkdir -p "$2"; cp -r "$1/." "$2/"; rm -rf "$2/.git"; else echo "   missing $1"; fi; }
  run_installer() { if [ -x "$1/install.sh" ]; then (cd "$1" && shift && TERM="${TERM:-xterm}" ./install.sh "$@" </dev/null >/dev/null 2>&1) || echo "   ($(basename "$1") install.sh reported an error; the check below shows if anything is missing)"; else echo "   missing $1"; fi; }
  run_installer "$S/WhiteSur-gtk-theme" -o solid -c light -c dark
  run_installer "$S/WhiteSur-icon-theme"
  run_installer "$S/WhiteSur-cursors"
  cp_theme "$S/Chicago95/Theme/Chicago95" "$T/Chicago95"
  cp_theme "$S/Chicago95/Icons/Chicago95" "$I/Chicago95"
  cp_theme "$S/Chicago95/Cursors/Chicago95_Cursor_White" "$I/Chicago95_Cursor_White"
  cp_theme "$S/Windows-XP/Windows XP Luna" "$T/Windows XP Luna"
  cp_theme "$S/Windows-XP/Windows XP Royale Dark" "$T/Windows XP Royale Dark"
  cp_theme "$S/Windows-XP-icons" "$I/Windows-XP"
  for t in OS-X-Leopard Mac-OS-9 Mac-OS-X-Cheetah Windows-Classic Windows-7 Windows-10 Windows-10-Dark BeOS Nordic Nordic-Polar; do
    cp_theme "$S/$t" "$T/$t"
  done
  cp_theme "$S/dracula-gtk" "$T/Dracula"
  for t in Mac-OS-X-Cheetah Windows-7 Windows-10 Windows-10-Dark; do cp_theme "$S/$t-icons" "$I/$t"; done
  run_installer "$S/Fluent-gtk-theme" -d "$T" -t default -c light dark
  run_installer "$S/Fluent-icon-theme" -d "$I"
  mkdir -p "$S/catppuccin"
  for f in latte mocha; do
    [ -s "$S/catppuccin/$f.zip" ] || curl -fsSL -o "$S/catppuccin/$f.zip" \
      "https://github.com/catppuccin/gtk/releases/download/v1.0.3/catppuccin-$f-mauve-standard%2Bdefault.zip"
    [ -s "$S/catppuccin/$f.zip" ] && unzip -oq "$S/catppuccin/$f.zip" -d "$T" || echo "   could not get catppuccin $f"
  done
  # Ubuntu 10.04's Ambiance and Radiance (Ubuntu's light-themes package, unpacked, no sudo)
  if [ ! -d "$T/Ambiance" ] && command -v apt-get >/dev/null; then
    tmp="$(mktemp -d)"
    if (cd "$tmp" && apt-get download light-themes >/dev/null 2>&1); then
      dpkg-deb -x "$tmp"/light-themes_*.deb "$tmp/x"
      cp -r "$tmp/x/usr/share/themes/Ambiance" "$tmp/x/usr/share/themes/Radiance" "$T/"
    else
      echo "   (light-themes not available from apt: the Ubuntu 10.04 theme will look plain)"
    fi
    rm -rf "$tmp"
  fi
  for d in "$I"/*/; do [ -f "$d/index.theme" ] && gtk-update-icon-cache -q -f "$d" 2>/dev/null || true; done
  note "themes/icons: downloaded from upstream (see sources.txt) into ~/.themes and ~/.local/share/icons; sources in $CACHE"

  say "Downloading the systems' own default wallpapers"
  W="$CACHE/real-wallpapers"; mkdir -p "$W"
  get() { [ -s "$W/$1" ] || curl -fsSL -A "Mozilla/5.0" -o "$W/$1" "$2" || echo "   could not download $1"; }
  P=https://media.512pixels.net/downloads/macos-wallpapers-6k
  get lion.jpg $P/10-7-6k.jpg
  get jaguar.jpg $P/10-2-6k.jpg; get leopard.jpg $P/10-5-6k.jpg; get snowleopard.jpg $P/10-6-6k.jpg
  get bigsur-day.jpg $P/11-Big-Sur-Day-6k.jpg; get bigsur-night.jpg $P/11-Big-Sur-Night-6k.jpg
  get macos9.jpg https://media.512pixels.net/wp-content/uploads/2020/11/Mac-OS-Background.jpg
  WW=https://static.wikitide.net/windowswallpaperwiki
  get win7-harmony.jpg "$WW/5/50/Img0_%28Windows_7%29.jpg"; get win10-hero.jpg "$WW/4/44/Img0_%28Windows_10%29.jpg"
  get win11-bloom.jpg "$WW/5/57/Img0_%28Windows_11%29.jpg"; get win11-bloom-dark.jpg "$WW/f/f3/Img19_%28Windows_11%29.jpg"
  get xp-bliss.jpg https://www.windowslatest.com/wp-content/uploads/2024/10/Windows-XP-Bliss-Wallpaper-4K.jpg
  if [ ! -s "$W/ubuntu-1004.jpg" ]; then
    get ubuntu-wallpapers_0.31.10_all.deb http://old-releases.ubuntu.com/ubuntu/pool/main/u/ubuntu-wallpapers/ubuntu-wallpapers_0.31.10_all.deb
    if [ -s "$W/ubuntu-wallpapers_0.31.10_all.deb" ]; then
      rm -rf "$W/deb"; dpkg-deb -x "$W/ubuntu-wallpapers_0.31.10_all.deb" "$W/deb"
      cp "$W/deb/usr/share/backgrounds/warty-final-ubuntu.png" "$W/ubuntu-1004.jpg"
    fi
  fi
  # two single files instead of two large wallpaper repositories
  mkdir -p "$CACHE/WhiteSur-wallpapers/Wallpaper-nord" "$CACHE/dracula-wallpaper/first-collection"
  for v in light dark; do
    f="$CACHE/WhiteSur-wallpapers/Wallpaper-nord/WhiteSur-nord-$v.png"
    [ -s "$f" ] || curl -fsSL -o "$f" "https://raw.githubusercontent.com/vinceliuice/WhiteSur-wallpapers/5c1d7ca20b8de0a7efe443792c19e49277262e02/Wallpaper-nord/WhiteSur-nord-$v.png" || echo "   could not download nord-$v"
  done
  f="$CACHE/dracula-wallpaper/first-collection/base.png"
  [ -s "$f" ] || curl -fsSL -o "$f" "https://raw.githubusercontent.com/dracula/wallpaper/f2b8cc4223bcc2dfd5f165ab80f701bbb84e3303/first-collection/base.png" || echo "   could not download dracula"
fi

# ----------------------------------------------------------------------------- the app
say "Installing Theme Toggle into $APP"
mkdir -p "$APP/themes"
for f in theme_toggle.py build_themes.py gen_wallpapers.py qa_themes.py make_wallpapers.py check_install.py run-build.sh in-session.sh; do
  install -m 755 "$HERE/$f" "$APP/$f"
done
# themes: copy each side's files (keeping any preview picture already there) and put this
# home folder into the paths
python3 - "$HERE/themes" "$APP/themes" "$HOME" <<'PY'
import os, shutil, sys
src, dst, home = sys.argv[1:]
for tid in sorted(os.listdir(src)):
    for root, dirs, files in os.walk(os.path.join(src, tid)):
        rel = os.path.relpath(root, src)
        parts = rel.split(os.sep)
        if len(parts) == 2 and parts[1] in ("light", "dark"):  # a side: replace its files
            side = os.path.join(dst, rel)
            if os.path.isdir(side):
                for item in os.listdir(side):
                    if item != "preview.png":
                        p = os.path.join(side, item)
                        shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            data = open(os.path.join(root, f), "rb").read()
            out = os.path.join(dst, rel, f)
            with open(out, "wb") as fh:
                fh.write(data.replace(b"@HOME@", home.encode()))
print("   23 themes" if len(os.listdir(src)) == 23 else f"   {len(os.listdir(src))} themes")
PY

# the macOS-style themes' extras: Apple menu-button logos and the Lion dock shelves
mkdir -p "$I" "$HOME/.local/share/plank/themes"
cp "$HERE/assets/apple-logo-dark.svg" "$HERE/assets/apple-logo-light.svg" "$I/"
cp -r "$HERE/assets/plank/Lion" "$HERE/assets/plank/Lion-Dark" "$HOME/.local/share/plank/themes/"
for v in Light Dark; do
  [ -d "$T/WhiteSur-$v-solid/plank" ] && ln -sfn "$T/WhiteSur-$v-solid/plank" "$HOME/.local/share/plank/themes/WhiteSur-$v"
done

# Chromium as the pinned browser: a copy of its launcher that Plank can match to its windows
for c in /usr/share/applications/chromium-browser.desktop /usr/share/applications/chromium.desktop; do
  if [ -f "$c" ]; then
    mkdir -p "$HOME/.local/share/applications"
    sed '/^StartupWMClass=/d; s/^\(\[Desktop Entry\]\)$/\1\nStartupWMClass=chromium-browser/' "$c" \
      > "$HOME/.local/share/applications/chromium-browser.desktop"
    break
  fi
done

# menu entry and desktop shortcut
desk="$HOME/.local/share/applications/theme-toggle.desktop"
mkdir -p "$(dirname "$desk")"
cat > "$desk" <<EOF
[Desktop Entry]
Type=Application
Name=Theme Toggle
Comment=Switch your whole desktop look between saved themes
Exec=python3 $APP/theme_toggle.py
Icon=preferences-desktop-theme
Terminal=false
Categories=Settings;DesktopSettings;
StartupNotify=true
EOF
dt="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$dt" ]; then
  install -m 755 "$desk" "$dt/theme-toggle.desktop"
  gio set "$dt/theme-toggle.desktop" metadata::trusted true 2>/dev/null || true
fi
command -v fc-cache >/dev/null && fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
note "app: $APP (theme_toggle.py + themes), menu entry $desk, desktop shortcut, Lion dock themes, Apple logos"

if [ -z "$ASSETS" ]; then
  say "Making wallpapers"
  THEME_TOGGLE_SRC="$CACHE" python3 "$APP/make_wallpapers.py" 2>&1 | grep -v "PyGIWarning\|require_version\|from gi.repository"
fi

say "Checking"
python3 "$APP/check_install.py" || true

# ----------------------------------------------------------------------------- optional finish
in_session() { [ -n "${DISPLAY:-}" ] || pgrep -u "$(id -u)" -x xfce4-session >/dev/null; }
if [ "$PREVIEWS" = 1 ]; then
  if in_session; then
    say "Taking preview pictures (the desktop will switch through every theme)"
    ids=$(ls "$APP/themes" | grep -v '^_')
    args=""; for t in $ids; do for m in light dark; do [ -d "$APP/themes/$t/$m" ] && args="$args $t:$m"; done; done
    before=$(python3 -c "import json;s=json.load(open('$APP/state.json'));print(s.get('active',''),s.get('active_mode','light'))" 2>/dev/null || true)
    "$APP/run-build.sh" --retake $args
    [ -n "$before" ] && [ -z "$APPLY" ] && "$APP/in-session.sh" theme_toggle.py apply $before >/dev/null
  else
    echo "(--previews needs the desktop session: log in and run $APP/run-build.sh --retake <id>:<light|dark> ...)"
  fi
fi
if [ -n "$APPLY" ]; then
  if in_session; then
    say "Switching to $APPLY ${APPLY_MODE}"
    if [ -n "${DISPLAY:-}" ]; then python3 "$APP/theme_toggle.py" apply "$APPLY" $APPLY_MODE
    else "$APP/in-session.sh" theme_toggle.py apply "$APPLY" $APPLY_MODE; fi
  else
    echo "(log in to the desktop, then open Theme Toggle to pick $APPLY)"
  fi
fi

say "Done. Open Theme Toggle from the menu (Settings) or the desktop shortcut."
echo "What was installed is listed in $LOG"
