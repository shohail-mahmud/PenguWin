"""Conservative cleanup for PenguWin-owned state. Does not remove shared WSL."""
from pathlib import Path
import json
import os
import shutil
import stat
from .ownership import verify_ownership

DATA_MARKER = 'penguwin-data.json'


def _is_link_or_reparse(p):
    st = p.lstat()
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & 0x400)


def _check_tree(root):
    if _is_link_or_reparse(root):
        raise RuntimeError('The data directory is a link or junction. Refusing automatic cleanup.')
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            if _is_link_or_reparse(Path(current) / name):
                raise RuntimeError('The data directory contains a link or junction. Refusing automatic cleanup.')


def mark_new_data_directory(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if _is_link_or_reparse(root):
        raise RuntimeError('The PenguWin data directory is a link or junction.')
    marker = root / DATA_MARKER
    if marker.exists():
        if _is_link_or_reparse(marker):
            raise RuntimeError('The PenguWin data marker is a link.')
        try:
            if json.loads(marker.read_text(encoding='utf-8')) == {'owner': 'PenguWin', 'format': 1}:
                return
        except (OSError, ValueError):
            pass
        raise RuntimeError('The PenguWin data marker is invalid.')
    if any(root.iterdir()):
        raise RuntimeError('Existing data has no ownership marker. PenguWin will not modify or delete it automatically.')
    marker.write_text(json.dumps({'owner': 'PenguWin', 'format': 1}), encoding='utf-8')


def uninstall(backend, host, *, status):
    """Unregister only a proven-owned distro, then remove only marked app state.

    The caller must ask the user to confirm permanent data loss first.
    The caller must pass the actual app backend and Windows host adapter.
    """
    from .config import DISTRO_NAME
    if backend.distro != DISTRO_NAME:
        raise RuntimeError('Unexpected distro name. Nothing was removed.')
    root = Path(backend.download_dir).parent
    registration = host.get_registration(backend.distro)
    if registration is not None and not verify_ownership(backend, registration):
        raise RuntimeError('A matching WSL distribution exists, but ownership is not verified. Nothing was removed.')
    if root.exists():
        if root.name != 'LinuxLauncher' or not (root / DATA_MARKER).is_file():
            raise RuntimeError('The app data directory is not marked as PenguWin-owned. Nothing was removed.')
        if json.loads((root / DATA_MARKER).read_text(encoding='utf-8')) != {'owner': 'PenguWin', 'format': 1}:
            raise RuntimeError('The app data marker is invalid. Nothing was removed.')
        _check_tree(root)
    elif registration is not None:
        raise RuntimeError('The app data directory is missing. The distribution was not removed.')

    # Clear only a resume entry whose value matches our recorded command.
    host.clear_resume()
    if registration is not None:
        status('Removing the PenguWin-owned Debian distribution and all files inside it.')
        result = host.unregister_distro(backend.distro)
        if result.returncode:
            raise RuntimeError('WSL refused to remove the distribution: ' + (result.stderr or result.stdout or 'unknown error'))
        if host.get_registration(backend.distro) is not None:
            raise RuntimeError('The distribution is still registered. Local files were not removed.')
    if root.exists():
        status('Removing PenguWin downloads and local data.')
        _check_tree(root)
        shutil.rmtree(root)
    status('App data removed. Shared Windows WSL components were left unchanged.')
