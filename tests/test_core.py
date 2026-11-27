"""Offline tests. No WSL, no network required.

    python -m pytest -q      (or)      python tests/test_core.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from core.backend import MockBackend  # noqa: E402
from core.downloader import download, sha256_file  # noqa: E402


def test_brand_and_author():
    assert config.APP_NAME == "PenguWin"
    assert config.APP_AUTHOR == "Shohail Mahmud"
    assert "Copyright (c) 2026 Shohail Mahmud" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert config.DISTRO_NAME == "LinuxLauncher-Debian"  # preserve existing installs


def test_catalog_shape():
    cat = config.catalog()
    ids = [a["id"] for a in cat["apps"]]
    assert len(ids) == len(set(ids)), "duplicate app ids"
    cats = {c["id"] for c in cat["categories"]}
    for a in cat["apps"]:
        assert a["category"] in cats, a["id"]
        assert a["apt"], a["id"]
        assert a["launch"], a["id"]
        assert a.get("license"), f"{a['id']} must declare a licence (legal requirement)"


def test_sources_are_official_hosts():
    ok_hosts = ("debian.org",)
    for s in config.sources()["sources"]:
        assert any(h in s["url"] for h in ok_hosts), f"non-official host: {s['url']}"
        assert s["url"].startswith("https://")


def test_active_source_is_pinned_wsl_rootfs():
    source = config.active_source()
    assert source["id"] == "debian-official-wsl-x64"
    assert len(source["sha256"]) == 64


def test_mock_flow():
    b = MockBackend()
    cat = {a["id"]: a for a in config.catalog()["apps"]}
    assert not b.distro_installed()
    b.install_distro(progress=lambda *_: None, status=lambda *_: None)
    assert b.distro_installed()
    b.install_app(cat["gimp"], status=lambda *_: None)
    assert b.app_state(cat["gimp"]).installed
    b.launch_app(cat["gimp"])
    assert b.app_state(cat["gimp"]).running
    b.remove_app(cat["gimp"], status=lambda *_: None)
    assert not b.app_state(cat["gimp"]).installed


def test_download_and_checksum(tmp_path: Path):
    # local file:// URL keeps the test fully offline
    src = tmp_path / "payload.bin"
    src.write_bytes(b"hello linux" * 1000)
    digest = sha256_file(src)

    dst = tmp_path / "out.bin"
    seen = []
    download(src.as_uri(), dst, sha256=digest, progress=lambda d, t: seen.append((d, t)))
    assert dst.read_bytes() == src.read_bytes()
    assert seen and seen[-1][0] == dst.stat().st_size


def test_download_checksum_mismatch(tmp_path: Path):
    src = tmp_path / "payload.bin"
    src.write_bytes(b"x" * 10)
    dst = tmp_path / "out.bin"
    try:
        download(src.as_uri(), dst, sha256="0" * 64)
    except Exception as e:  # DownloadError
        assert "Checksum mismatch" in str(e)
        assert not dst.exists()
    else:
        raise AssertionError("expected a checksum failure")


if __name__ == "__main__":
    import inspect

    failures = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            if inspect.signature(fn).parameters:
                with tempfile.TemporaryDirectory() as d:
                    fn(Path(d))
            else:
                fn()
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            failures += 1
            print(f"FAIL {name}: {e}")
    print("\n", "all good" if not failures else f"{failures} failed")
    raise SystemExit(1 if failures else 0)
