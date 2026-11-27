"""Loads the JSON data files and resolves paths (works frozen or from source)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "PenguWin"
APP_AUTHOR = "Shohail Mahmud"
APP_VERSION = "0.2.8"
DISTRO_NAME = "LinuxLauncher-Debian"  # Legacy WSL identifier retained for existing installations.


def app_dir() -> Path:
    """Folder containing data/ - works both from source and PyInstaller --onefile."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    # core/config.py -> project root (which holds data/)
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    return app_dir() / "data"


def user_data_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    # Legacy name keeps earlier versions' data in place.
    return Path(base) / "LinuxLauncher"


def user_data_dir() -> Path:
    p = user_data_path()
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_json(name: str) -> dict:
    with open(data_dir() / name, "r", encoding="utf-8") as f:
        return json.load(f)


def plain_dir() -> Path:
    """Working directory for the Linux test harness (rootfs + downloads)."""
    p = user_data_dir() / "linuxroot"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sources() -> dict:
    return load_json("sources.json")


def catalog() -> dict:
    return load_json("catalog.json")


def active_source() -> dict:
    """Use Debian's WSL root filesystem, not a cloud disk image."""
    return next(s for s in sources()["sources"] if s["id"] == "debian-official-wsl-x64")
