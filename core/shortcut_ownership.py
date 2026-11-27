"""Track hashes of installer-created shortcuts. Never follow links for cleanup."""
import ctypes
import hashlib
import hmac
import os
from pathlib import Path

UNINSTALL_KEY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\PenguWinShohailMahmud'
KINDS = {'desktop': (0x10, 'DesktopShortcutHash'), 'start': (0x02, 'StartShortcutHash')}


def shortcut_path(kind):
    if kind not in KINDS or os.name != 'nt':
        raise ValueError('Invalid shortcut or platform')
    buf = ctypes.create_unicode_buffer(32768)
    rc = ctypes.windll.shell32.SHGetFolderPathW(None, KINDS[kind][0], None, 0, buf)
    if rc != 0 or not buf.value:
        raise OSError('Cannot resolve the Windows shortcut folder')
    return Path(buf.value) / 'PenguWin.lnk'


def digest(path):
    p = Path(path)
    st = p.lstat()
    if not p.is_file() or p.is_symlink() or getattr(st, 'st_file_attributes', 0) & 0x400:
        raise ValueError('Shortcut is not a regular file')
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def record(kind):
    import winreg
    value = digest(shortcut_path(kind))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
        winreg.SetValueEx(key, KINDS[kind][1], 0, winreg.REG_SZ, value)


def matches(kind):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_64KEY) as key:
            stored = winreg.QueryValueEx(key, KINDS[kind][1])[0]
        return isinstance(stored, str) and hmac.compare_digest(stored, digest(shortcut_path(kind)))
    except (OSError, ValueError, TypeError, KeyError):
        return False
