"""Register the bundled, OFL-licensed body font privately on Windows."""
import os
from .config import app_dir


def load_windows_fonts():
    if os.name != 'nt':
        return
    import ctypes
    path = app_dir() / 'assets' / 'fonts' / 'Quicksand.ttf'
    if path.is_file():
        ctypes.windll.gdi32.AddFontResourceExW(str(path), 0x10, 0)
