#!/usr/bin/env python3
"""
One-file installer / CLI. Same backend as the GUI, no window required.

  python installer.py doctor            # check Windows, WSL2, WSLg
  python installer.py setup             # download Debian + import into WSL2
  python installer.py install gimp vlc  # install apps by catalog id
  python installer.py list              # show the catalog
  python installer.py launch gimp
  python installer.py shortcut gimp     # write a desktop .cmd launcher
  python installer.py remove gimp
  python installer.py destroy           # delete the WSL instance

Add --mock to simulate (works on any OS).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import config
from core.backend import MockBackend, WindowsWslBackend
from core.unix_backend import LinuxBackend
from core.setup_flow import RestartRequired


def make_backend(mock: bool, linux: bool = False, display: str = ":99"):
    if mock:
        return MockBackend()
    if linux:
        return LinuxBackend(config.active_source(), config.plain_dir(), display=display)
    return WindowsWslBackend(config.DISTRO_NAME, config.active_source(), config.user_data_dir() / "downloads")


def bar(done: int, total: int):
    if total <= 0:
        print(f"\r  {done/1e6:7.1f} MB", end="", flush=True)
        return
    pct = done * 100 / total
    filled = int(pct // 3)
    print(f"\r  [{'#' * filled}{'.' * (33 - filled)}] {pct:5.1f}%  {done/1e6:7.1f}/{total/1e6:.1f} MB", end="", flush=True)


def say(msg: str):
    print(f"\n> {msg}")


def cmd_doctor(b, _args) -> int:
    ok, msg = b.check_environment()
    print(("OK   " if ok else "FAIL ") + msg.splitlines()[0])
    for line in msg.splitlines()[1:]:
        print("      " + line)
    print(f"      distro '{config.DISTRO_NAME}' installed: {b.distro_installed()}")
    return 0 if ok else 1


def cmd_setup(b, args) -> int:
    ok, msg = b.check_environment()
    if not ok and not (b.name == "wsl2" and os.name == "nt"):
        print(msg, file=sys.stderr)
        return 1
    if b.distro_installed() and not args.force:
        print(f"'{config.DISTRO_NAME}' is already installed. Use --force to reinstall.")
        return 0
    if b.distro_installed() and args.force:
        print("Automatic forced reinstall is disabled. Use the confirmed uninstall action first.", file=sys.stderr)
        return 1
    try:
        b.install_distro(progress=bar, status=say)
    except RestartRequired as e:
        print("\n" + str(e))
        return 0
    print("\nDone.")
    return 0


def cmd_install(b, args) -> int:
    catalog = {a["id"]: a for a in config.catalog()["apps"]}
    rc = 0
    for app_id in args.apps:
        app = catalog.get(app_id)
        if not app:
            print(f"unknown app id: {app_id}", file=sys.stderr)
            rc = 1
            continue
        try:
            b.install_app(app, status=say)
        except Exception as e:  # noqa: BLE001
            print(f"failed: {e}", file=sys.stderr)
            rc = 1
    return rc


def cmd_list(_b, _args) -> int:
    cat = config.catalog()
    by_cat: dict[str, list] = {}
    for a in cat["apps"]:
        by_cat.setdefault(a["category"], []).append(a)
    for c in cat["categories"]:
        apps = by_cat.get(c["id"], [])
        if not apps:
            continue
        print(f"\n{c['label']}")
        for a in apps:
            print(f"  {a['id']:<18} {a['name']:<22} {a['summary']}")
    print("\nUse: python installer.py install <id> [<id> ...]")
    return 0


def cmd_launch(b, args) -> int:
    catalog = {a["id"]: a for a in config.catalog()["apps"]}
    app = catalog[args.app_id]
    b.launch_app(app)
    print(f"Launched {app['name']}. The window should appear on your desktop.")
    return 0


def cmd_shortcut(b, args) -> int:
    catalog = {a["id"]: a for a in config.catalog()["apps"]}
    app = catalog[args.app_id]
    out = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
    if not out.exists():
        out = Path.home()
    p = b.create_shortcut(app, out_dir=out)
    print(f"Shortcut: {p}")
    return 0


def cmd_remove(b, args) -> int:
    catalog = {a["id"]: a for a in config.catalog()["apps"]}
    b.remove_app(catalog[args.app_id], status=say)
    return 0


def cmd_destroy(b, args) -> int:
    if b.name != "wsl2":
        print("Uninstall is restricted to the Windows backend.", file=sys.stderr)
        return 1
    if not args.yes:
        print("WARNING: This deletes PenguWin's Linux apps and ALL files inside its Debian instance.")
        if not sys.stdin.isatty() or input("Type DELETE to continue: ") != "DELETE":
            print("Cancelled.")
            return 1
    b.remove_distro(status=say)
    print("PenguWin data removed. Delete PenguWin.exe manually. Shared WSL remains installed.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="PenguWin installer (WSL2 + Debian)")
    ap.add_argument("--mock", action="store_true", help="simulate; no WSL needed")
    ap.add_argument("--linux", action="store_true", help="run against a local chroot harness (testing on Linux)")
    ap.add_argument("--display", default=":99", help="X display for --linux launches")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check environment")

    p = sub.add_parser("setup", help="download Debian and import into WSL2")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("install", help="install apps from Debian's apt repo")
    p.add_argument("apps", nargs="+")

    sub.add_parser("list", help="show the catalog")

    p = sub.add_parser("launch", help="launch an installed app")
    p.add_argument("app_id")

    p = sub.add_parser("shortcut", help="write a desktop .cmd launcher")
    p.add_argument("app_id")

    p = sub.add_parser("remove", help="uninstall an app")
    p.add_argument("app_id")

    p = sub.add_parser("destroy", help="remove PenguWin-owned Linux data; leaves shared WSL")
    p.add_argument("--yes", action="store_true", help="confirm permanent deletion of PenguWin Linux data")

    args = ap.parse_args(argv)
    b = make_backend(args.mock, args.linux, args.display)

    table = {
        "doctor": cmd_doctor,
        "setup": cmd_setup,
        "install": cmd_install,
        "list": cmd_list,
        "launch": cmd_launch,
        "shortcut": cmd_shortcut,
        "remove": cmd_remove,
        "destroy": cmd_destroy,
    }
    try:
        return table[args.cmd](b, args)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
