"""Discover visible desktop entries in PenguWin's verified Debian installation."""
import base64
import binascii
import configparser
import io
import re
import shlex
import struct
import subprocess
from pathlib import PurePosixPath
from . import platform_win as pw

# Encode paths and contents so newlines, tabs and Unicode are transported safely.
SCAN_SCRIPT = r'''set -e
for dir in /usr/share/applications /home/penguwin/.local/share/applications; do
    if [ -d "$dir" ]; then
        find "$dir" -maxdepth 4 -type f -name '*.desktop' -exec sh -c '
          for f do
            [ "$(wc -c < "$f")" -le 262144 ] || continue
            printf "%s" "$f" | base64 -w 0
            printf "\t"
            base64 -w 0 < "$f"
            printf "\n"
          done' sh {} +
    fi
done
'''


def permitted_path(value):
    if not isinstance(value,str) or '\x00' in value or '\n' in value:
        return False
    p = PurePosixPath(value)
    if not p.is_absolute() or '..' in p.parts or p.suffix != '.desktop':
        return False
    return (value.startswith('/usr/share/applications/') or value.startswith('/home/penguwin/.local/share/applications/'))


def parse_desktops(raw):
    by_id = {}
    for line in raw.splitlines():
        try:
            path_b64, data_b64 = line.split('\t', 1)
            path = base64.b64decode(path_b64, validate=True).decode('utf-8')
            text = base64.b64decode(data_b64, validate=True).decode('utf-8-sig')
            if not permitted_path(path):
                continue
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.read_file(io.StringIO(text))
            d = parser['Desktop Entry']
            ident = PurePosixPath(path).name
            if d.get('Hidden','false').lower() == 'true' or d.get('NoDisplay','false').lower() == 'true':
                by_id[ident] = None
                continue
            if d.get('Type','') != 'Application' or not d.get('Name') or not (d.get('Exec') or d.get('DBusActivatable','false').lower() == 'true'):
                continue
            if d.get('Terminal','false').lower() == 'true':
                continue
            # Desktop-environment preference panels are not standalone apps.
            categories = set(d.get('Categories', '').split(';'))
            if categories & {'X-XFCE-SettingsDialog', 'X-GNOME-Settings-Panel'}:
                continue
            entry = {'name': d.get('Name'), 'kind': 'desktop', 'target': path}
            command = d.get('Exec', '').strip()
            if command:
                entry['exec_line'] = command
            working_dir = d.get('Path', '').strip()
            if working_dir:
                entry['working_dir'] = working_dir
            icon = d.get('Icon', '').strip()
            if icon:
                entry['desktop_icon'] = icon
            if icon and len(icon) <= 240:
                if re.fullmatch(r'[A-Za-z0-9_.+\-]+', icon) and icon not in ('.', '..'):
                    entry['icon_name'] = icon.removesuffix('.png')
                elif (re.fullmatch(r'/[A-Za-z0-9_./+\-]+\.(?:png|xpm)', icon) and '..' not in PurePosixPath(icon).parts
                      and icon.startswith(('/usr/share/icons/', '/usr/share/pixmaps/', '/home/penguwin/.local/share/icons/'))):
                    entry['icon_name'] = icon
            by_id[ident] = entry
        except (ValueError, UnicodeError, binascii.Error, KeyError, configparser.Error):
            continue
    return sorted((e for e in by_id.values() if e), key=lambda e:e['name'].casefold())


def discover(backend):
    backend._require_owned()
    p = pw.wsl_run(backend.distro, SCAN_SCRIPT, user='penguwin', timeout=120)
    if p.returncode:
        raise RuntimeError('Could not scan Debian apps: ' + (p.stderr or p.stdout or 'unknown error'))
    entries = parse_desktops(p.stdout or '')
    names = list(dict.fromkeys(e['icon_name'] for e in entries if e.get('icon_name')))[:150]
    if names:
        # Resolve PNG and XPM icons in one read-only, non-root call. Do not execute the
        # desktop entry or interpret unapproved icon paths. Missing/SVG-only
        # icons retain a monogram in the UI.
        script = '''for n in NAMES; do
  case "$n" in /*) direct="$n";; *) direct="/nonexistent-penguwin-icon";; esac
  for f in "$direct" /usr/share/icons/hicolor/64x64/apps/"$n".png /usr/share/icons/hicolor/48x48/apps/"$n".png /usr/share/icons/hicolor/128x128/apps/"$n".png /usr/share/icons/hicolor/32x32/apps/"$n".png /usr/share/pixmaps/"$n".png /usr/share/icons/hicolor/256x256/apps/"$n".png /usr/share/icons/locolor/48x48/apps/"$n".png /usr/share/pixmaps/"$n"_48x48.xpm /usr/share/pixmaps/"$n".xpm /usr/share/pixmaps/"$n"_32x32.xpm /usr/share/icons/hicolor/48x48/apps/"$n".xpm; do
    if [ -f "$f" ] && [ "$(wc -c < "$f")" -le 131072 ]; then
      case "$f" in *.xpm) fmt=xpm;; *) fmt=png;; esac
      printf "%s\t%s\t" "$n" "$fmt"; base64 -w 0 < "$f"; printf "\n"; break
    fi
  done
done'''.replace('NAMES', ' '.join(shlex.quote(n) for n in names), 1)
        try:
            result = pw.wsl_run(backend.distro, script, user='penguwin', timeout=120)
            icons = {}
            if result.returncode == 0:
                for line in (result.stdout or '').splitlines():
                    try:
                        name, fmt, encoded = line.split('\t', 2)
                        if name not in names or len(encoded) > 174764:
                            continue
                        data = base64.b64decode(encoded, validate=True)
                        if fmt == 'xpm':
                            from .xpm_icons import xpm_to_png
                            data = xpm_to_png(data)
                            encoded = base64.b64encode(data).decode('ascii')
                        elif fmt != 'png':
                            continue
                        if len(data) < 24 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
                            continue
                        w, h = struct.unpack('>II', data[16:24])
                        if 0 < w <= 512 and 0 < h <= 512:
                            icons[name] = encoded
                    except (ValueError, SyntaxError, binascii.Error, struct.error):
                        continue
            for entry in entries:
                if entry.get('icon_name') in icons:
                    entry['icon_data'] = icons[entry['icon_name']]
        except (OSError, subprocess.TimeoutExpired):
            pass  # Icon discovery is optional and must not hide apps.
    return entries
