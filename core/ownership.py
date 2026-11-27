"""Ownership checks for a WSL distribution. Fail closed before destructive actions."""
import json
import os
from pathlib import Path

MARKER_NAME = 'penguwin-owned.json'


def install_location(backend):
    return Path(backend.download_dir) / 'distro'


def marker_path(backend):
    return Path(backend.download_dir).parent / MARKER_NAME


def normalize(path):
    return os.path.normcase(os.path.normpath(str(path))).replace('\\\\?\\', '')


def record_ownership(backend):
    marker = marker_path(backend)
    marker.parent.mkdir(parents=True, exist_ok=True)
    tmp = marker.with_suffix('.tmp')
    tmp.write_text(json.dumps({'format': 1, 'distro': backend.distro, 'path': str(install_location(backend))}), encoding='utf-8')
    os.replace(tmp, marker)


def verify_ownership(backend, registration):
    """Require both our marker and matching Windows-registered install path."""
    if registration is None:
        return False
    try:
        marker_file = marker_path(backend)
        st = marker_file.lstat()
        if marker_file.is_symlink() or getattr(st, 'st_file_attributes', 0) & 0x400:
            return False
        marker = json.loads(marker_file.read_text(encoding='utf-8'))
        return (marker.get('format') == 1 and marker.get('distro') == backend.distro
                and normalize(marker.get('path', '')) == normalize(install_location(backend))
                and normalize(registration) == normalize(install_location(backend)))
    except (OSError, ValueError, TypeError):
        return False


def mark_ready(backend):
    path = Path(backend.download_dir).parent / 'penguwin-ready.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps({'format': 1, 'distro': backend.distro}), encoding='utf-8')
    os.replace(temp, path)


def is_ready(backend):
    path = Path(backend.download_dir).parent / 'penguwin-ready.json'
    try:
        st = path.lstat()
        if path.is_symlink() or getattr(st, 'st_file_attributes', 0) & 0x400:
            return False
        return json.loads(path.read_text(encoding='utf-8')) == {'format': 1, 'distro': backend.distro}
    except (OSError, ValueError):
        return False
