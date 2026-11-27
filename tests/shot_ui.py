#!/usr/bin/env python3
"""
Drives the real Tk GUI (with the mock backend) through a few states and saves
screenshots. Used to produce docs/screenshots and to smoke-test the UI.

    Xvfb :99 -screen 0 1200x820x24 &
    DISPLAY=:99 python tests/shot_ui.py docs/screenshots
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from core.backend import MockBackend  # noqa: E402
from main import LauncherApp  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "screenshots")
OUT.mkdir(parents=True, exist_ok=True)


def grab(app, name: str):
    app.update_idletasks()
    app.update()
    time.sleep(0.35)
    path = OUT / name
    w, h = app.winfo_width(), app.winfo_rootx() and app.winfo_width()
    # capture the window area from the root X display, then crop
    tmp = "/tmp/_full.png"
    subprocess.run(["import", "-window", "root", tmp], check=False)
    from PIL import Image

    im = Image.open(tmp)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    im.crop((x, y, x + app.winfo_width(), y + app.winfo_height())).save(path)
    print("saved", path)


def main():
    b = MockBackend()
    app = LauncherApp(b, config.catalog(), config.sources(), auto_setup=False)
    app.geometry("1160x760+0+0")
    app.update()
    time.sleep(0.4)

    # 1. fresh state
    grab(app, "01-setup-needed.png")

    # 2. distro set up, nothing installed
    b.install_distro(progress=lambda *a: None, status=lambda *a: None)
    app.refresh_environment()
    app._refresh_distro_card()
    app._render_apps()
    grab(app, "02-ready.png")

    # 3. a couple of apps installed + one running
    cat = {a["id"]: a for a in config.catalog()["apps"]}
    for k in ("gimp", "vlc", "xterm"):
        b._installed.add(k)
    b._running.add("xterm")
    app.refresh_states()
    time.sleep(0.8)
    app.update()
    grab(app, "03-installed.png")

    # 4. legal window
    app.open_legal()
    app.update()
    time.sleep(0.5)
    tops = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
    if tops:
        t = tops[-1]
        t.geometry("820x620+150+40")
        app.update()
        time.sleep(0.4)
        tmp = "/tmp/_full2.png"
        subprocess.run(["import", "-window", "root", tmp], check=False)
        from PIL import Image

        im = Image.open(tmp)
        x, y = t.winfo_rootx(), t.winfo_rooty()
        im.crop((x, y, x + t.winfo_width(), y + t.winfo_height())).save(OUT / "04-legal.png")
        print("saved", OUT / "04-legal.png")
        t.destroy()

    # 5. maintenance window
    app.open_maintenance()
    app.update()
    time.sleep(0.4)
    tops = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
    if tops:
        t = tops[-1]
        t.geometry("800x560+150+40")
        app.update()
        time.sleep(0.3)
        tmp = "/tmp/_full3.png"
        subprocess.run(["import", "-window", "root", tmp], check=False)
        from PIL import Image

        im = Image.open(tmp)
        x, y = t.winfo_rootx(), t.winfo_rooty()
        im.crop((x, y, x + t.winfo_width(), y + t.winfo_height())).save(OUT / "05-maintenance.png")
        print("saved", OUT / "05-maintenance.png")

    app.destroy()


if __name__ == "__main__":
    main()
