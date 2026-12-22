# Theme Toggle for XFCE

A small GTK app that switches your whole XFCE desktop between complete looks in one click:
panel layout, window borders, widgets, icons, cursor, fonts, wallpaper and the Plank dock. Every
theme has a light and a dark side, chosen with a **Dark** switch on its card.
Largely built using claude in a few hours, running on my 2009 Macbook 13in.

It comes with 23 themes:

| Apple | Windows | Others |
|---|---|---|
| macOS Lion clone (menu bar + dock) | Windows 95 | Linux Mint (stock) |
| Mac OS 9 | Windows 2000 | Ubuntu 10.04 |
| Mac OS X Jaguar | Windows XP (Bliss) | BeOS |
| Mac OS X Leopard | Windows 7 | NeXTSTEP |
| Mac OS X Snow Leopard | Windows 10 | Catppuccin, Nord, Dracula |
| macOS Big Sur | Windows 11 (centred taskbar) | Synthwave, Matrix |
| | | Battery saver, Big & clear |

You can also save your own desktop as a new theme, or as the light or dark side of one.

Made for **Linux Mint XFCE** (tested on Mint 27 with Xfce 4.20, 1280×800). Other Ubuntu-based
XFCE systems should work too.

## Install

```sh
git clone https://github.com/CamiBurger/xfce-theme-toggle.git
cd xfce-theme-toggle
./install.sh
```

The installer:

- offers to `sudo apt install` any missing packages and asks first. These are Plank, the window
  title plugin, Chromium, Inter, the build tools for WhiteSur, and so on. Use `--no-apt` to skip
  this. Nothing else uses sudo.
- downloads the theme and icon packs from their own projects, pinned to the versions the
  themes were made with (see [`sources.txt`](sources.txt)), and puts them in `~/.themes` and
  `~/.local/share/icons`. That is about 800 MB of downloads, cached in
  `~/.cache/theme-toggle-src`.
- downloads each system's real default wallpaper (Bliss, Harmony, Bloom, Aqua and so on) and
  draws the rest.
- installs the app in `~/.local/share/theme-toggle`, with a menu entry (Settings → Theme Toggle)
  and a desktop shortcut.
- checks that every theme has what it needs and lists anything missing.

Options:

| | |
|---|---|
| `--assets FILE.tar.gz` | install from an assets archive instead of downloading (offline) |
| `--apply ID [light\|dark]` | switch to a theme at the end, e.g. `--apply windows-xp dark` |
| `--previews` | take the preview picture of every theme (about 15 minutes; the desktop flicks through all of them) |
| `--cache DIR` | where downloads are kept |
| `--no-apt` | don't offer to install packages |

Without `--previews`, theme cards show no picture until you apply a theme and press the
camera button. You can also run `~/.local/share/theme-toggle/run-build.sh --retake <id>:<light|dark> …`
later.

## Use

Open **Theme Toggle**. The current theme sits at the top and all the others are below it.

- **Apply** switches to a theme. **Dark** picks its dark side; flipping it on the current
  theme switches right away.
- **＋ / Save** stores the current desktop as a new theme, or as the light or dark side of an
  existing one.
- Before every switch the desktop is saved as a hidden "previous" theme, as an undo point.

Only the look changes. Keyboard, mouse, power and app settings are never touched.

From a terminal (also over ssh, through `in-session.sh`):

```sh
python3 ~/.local/share/theme-toggle/theme_toggle.py list
python3 ~/.local/share/theme-toggle/theme_toggle.py apply mac-os-x-snow-leopard dark
~/.local/share/theme-toggle/in-session.sh theme_toggle.py apply windows-11   # from ssh
```

## What is in this repository

| | |
|---|---|
| `theme_toggle.py` | the app (GUI + CLI) |
| `themes/<id>/` | the 23 themes: `theme.json` plus `light/` and `dark/` (xfconf XML, panel settings, gtk.css, Plank settings) |
| `install.sh`, `sources.txt` | installer and pinned upstream theme versions |
| `make_wallpapers.py`, `gen_wallpapers.py` | wallpaper maker (drawn ones + crops of the downloaded originals) |
| `build_themes.py` | how the themes were built; `--retake` takes preview pictures |
| `qa_themes.py`, `check_install.py` | checks: a live pass over every theme, and a quick file check |
| `assets/` | the Lion dock shelves and the Apple menu-button logo (from WhiteSur, GPL-3.0) |

Theme files store paths as `@HOME@`; the installer fills in your home folder.

## Notes

- The Lion theme looks best with the Lucida Grande font, which is not included. Without it you
  get the normal system font.
- Windows themes pin Chromium instead of Firefox, because it runs better on old machines. The app
  swaps any pinned Firefox for Chromium after each switch.
- To remove everything: delete `~/.local/share/theme-toggle`,
  `~/.local/share/applications/theme-toggle.desktop` and the desktop shortcut. The themes,
  icons and wallpapers it added are listed in `~/.local/share/theme-toggle/installed.txt`.

## Licence

The code and theme settings here are MIT licensed (see [LICENSE](LICENSE)).

The theme and icon packs are downloaded from their own projects and keep their own licences,
mostly GPL-3.0. The B00merang Project, vinceliuice (WhiteSur and Fluent), grassmunk (Chicago95),
EliverLara (Nordic), Dracula and Catppuccin all deserve the credit for them.

The real system wallpapers belong to Apple, Microsoft and Canonical. They are downloaded from
public archives (512pixels.net, the Windows Wallpaper Wiki and the Ubuntu archive) to your own
machine and are not included here.
