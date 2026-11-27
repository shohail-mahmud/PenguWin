"""
Backend abstraction.

Two implementations:
  * WindowsWslBackend  – the real thing: Debian inside WSL2 via wsl.exe
  * MockBackend        – simulated, so the GUI can be developed/tested on
                         Linux/macOS or without WSL. Used by the Docker demo.
"""

from __future__ import annotations

import abc
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

Status = Callable[[str], None]
Progress = Callable[[int, int], None]

# state names
INSTALLED = "installed"
RUNNING = "running"
UNKNOWN = "unknown"


@dataclass
class AppState:
    app_id: str
    installed: bool = False
    running: bool = False
    detail: str = ""


class Backend(abc.ABC):
    """Everything the GUI needs. Keep this small and boring."""

    name: str = "backend"

    # ---- environment -----------------------------------------------------
    @abc.abstractmethod
    def check_environment(self) -> tuple[bool, str]:
        """Is WSL/WSLg ready? (ok, human readable message)"""

    @abc.abstractmethod
    def distro_installed(self) -> bool: ...

    @abc.abstractmethod
    def install_distro(self, *, progress: Progress, status: Status) -> None:
        """Download Debian from the distributor's own server and import it."""

    @abc.abstractmethod
    def remove_distro(self, *, status: Status) -> None: ...

    # ---- apps ------------------------------------------------------------
    @abc.abstractmethod
    def app_state(self, app: dict) -> AppState: ...

    @abc.abstractmethod
    def install_app(self, app: dict, *, status: Status) -> None: ...

    @abc.abstractmethod
    def remove_app(self, app: dict, *, status: Status) -> None: ...

    @abc.abstractmethod
    def launch_app(self, app: dict) -> None: ...

    @abc.abstractmethod
    def run_raw(self, command: str, *, timeout: int = 900) -> tuple[int, str]: ...

    # ---- misc ------------------------------------------------------------
    @abc.abstractmethod
    def create_shortcut(self, app: dict, *, out_dir: Path) -> Path: ...


# ===========================================================================
# Real backend
# ===========================================================================


class WindowsWslBackend(Backend):
    name = "wsl2"

    def __init__(self, distro_name: str, source: dict, download_dir: Path):
        self.distro = distro_name
        self.source = source
        self.download_dir = download_dir
        self._children: list = []

    # -- environment -------------------------------------------------------
    def check_environment(self) -> tuple[bool, str]:
        from . import platform_win as pw

        if not pw.is_windows():
            return False, "This backend only runs on Windows."
        if not pw.wsl_available():
            return False, "Windows Linux support needs setup. The installer will request permission when needed."
        ok, info = pw.wsl_version_info()
        if not ok:
            return False, "WSL is present but `wsl --status` failed:\n" + info
        if not pw.wsl_has_wslg():
            return False, "WSL needs installation or an update for GUI apps."
        return True, "WSL2 with WSLg is ready."

    def _require_owned(self) -> None:
        from .platform_win import WindowsSetupHost
        from .ownership import verify_ownership
        registration = WindowsSetupHost().get_registration(self.distro)
        if not verify_ownership(self, registration):
            raise RuntimeError("The Debian instance is not verified as PenguWin-owned. No changes were made.")

    def distro_installed(self) -> bool:
        try:
            self._require_owned()
            from .ownership import is_ready
            return is_ready(self)
        except (OSError, RuntimeError, ValueError, ImportError):
            return False

    # -- distro ------------------------------------------------------------
    def install_distro(self, *, progress: Progress, status: Status) -> None:
        from . import platform_win as pw
        from .downloader import download

        from .setup_flow import ensure_debian
        ensure_debian(self, pw.WindowsSetupHost(), progress=progress, status=status)

    def remove_distro(self, *, status: Status) -> None:
        from .platform_win import WindowsSetupHost
        from .uninstall import uninstall
        uninstall(self, WindowsSetupHost(), status=status)

    # -- apt ---------------------------------------------------------------
    def _apt(self, args: str, *, status: Status | None = None, timeout: int = 1800) -> str:
        from . import platform_win as pw

        self._require_owned()
        cmd = "export DEBIAN_FRONTEND=noninteractive; apt-get " + args
        if status:
            first = args.split()[0]
            status({"update": "Refreshing package lists…", "install": "Installing packages…"}.get(first, "Working…"))
        p = pw.wsl_run(self.distro, cmd, timeout=timeout)
        out = (p.stdout or "") + (p.stderr or "")
        if p.returncode != 0:
            raise RuntimeError(f"apt-get {args} failed:\n{out[-4000:]}")
        return out

    # -- apps --------------------------------------------------------------
    def app_state(self, app: dict) -> AppState:
        from . import platform_win as pw

        if not self.distro_installed():
            return AppState(app["id"], detail="Debian is not installed yet")

        pkgs = " ".join(app["apt"])
        p = pw.wsl_run(self.distro, f"dpkg-query -W -f='${{Status}}' {pkgs} 2>/dev/null || true")
        installed = "install ok installed" in (p.stdout or "")

        exe = app["launch"].split()[0]
        q = pw.wsl_run(self.distro, f"pgrep -f {exe!r} >/dev/null 2>&1 && echo RUNNING || echo IDLE")
        running = "RUNNING" in (q.stdout or "")
        return AppState(app["id"], installed=installed, running=running)

    def install_app(self, app: dict, *, status: Status) -> None:
        status(f"Installing {app['name']} with apt…")
        self._apt("update", status=status)
        self._apt("install -y --no-install-recommends " + " ".join(app["apt"]), status=status)
        status(f"{app['name']} installed.")

    def remove_app(self, app: dict, *, status: Status) -> None:
        status(f"Removing {app['name']}…")
        self._apt("remove -y " + " ".join(app["apt"]), status=status)

    def launch_app(self, app: dict) -> None:
        from . import platform_win as pw

        self._require_owned()
        self._children.append(pw.wsl_launch_app(self.distro, app["launch"]))

    def run_raw(self, command: str, *, timeout: int = 900) -> tuple[int, str]:
        from . import platform_win as pw

        self._require_owned()
        p = pw.wsl_run(self.distro, command, user="penguwin", timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    # -- shortcut ----------------------------------------------------------
    def create_shortcut(self, app: dict, *, out_dir: Path) -> Path:
        raise RuntimeError("Shortcut creation is disabled until safe ownership tracking is available.")


# ===========================================================================
# Mock backend (demo / tests)
# ===========================================================================


class MockBackend(Backend):
    """Simulates timings so the UI can be inspected anywhere."""

    name = "mock"

    def __init__(self) -> None:
        self._distro = False
        self._installed: set[str] = set()
        self._running: set[str] = set()
        self.rng = random.Random(7)

    def check_environment(self) -> tuple[bool, str]:
        return True, "Mock environment (no WSL needed) - UI demo only."

    def distro_installed(self) -> bool:
        return self._distro

    def install_distro(self, *, progress: Progress, status: Status) -> None:
        total = 89_341_941
        status("Downloading Debian (simulated)…")
        for i in range(0, 101, 4):
            progress(int(total * i / 100), total)
            time.sleep(0.05)
        status("Importing Debian into WSL2 (simulated)…")
        time.sleep(0.8)
        self._distro = True
        status("Ready.")

    def remove_distro(self, *, status: Status) -> None:
        status("Removing Debian (simulated)…")
        time.sleep(0.4)
        self._distro = False
        self._installed.clear()

    def app_state(self, app: dict) -> AppState:
        return AppState(app["id"], installed=app["id"] in self._installed, running=app["id"] in self._running)

    def install_app(self, app: dict, *, status: Status) -> None:
        status(f"Installing {app['name']} (simulated)…")
        for _ in range(6):
            time.sleep(0.35)
        if app["id"] == "xeyes":  # let the demo show a failure path once
            raise RuntimeError("Simulated failure: package not found (demo only)")
        self._installed.add(app["id"])
        status(f"{app['name']} installed.")

    def remove_app(self, app: dict, *, status: Status) -> None:
        self._installed.discard(app["id"])
        status(f"{app['name']} removed.")

    def launch_app(self, app: dict) -> None:
        if app["id"] not in self._installed:
            raise RuntimeError("Not installed")
        self._running.add(app["id"])

    def run_raw(self, command: str, *, timeout: int = 900) -> tuple[int, str]:
        emu = {
            "cat /etc/os-release": 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n',
            "uname -a": "Linux mock 6.6.0-microsoft #1 SMP PREEMPT_DYNAMIC x86_64 GNU/Linux\n",
            "df -h /": "Filesystem Size Used Avail Use% Mounted on\n/dev/sdc 1.0T 2.1G 1.0T 1% /\n",
            "free -h": "               total        used        free\nMem:           1.9Gi       210Mi       1.2Gi\n",
        }
        for k, v in emu.items():
            if k in command:
                return 0, v
        return 0, f"(mock) ran: {command}\n"

    def create_shortcut(self, app: dict, *, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / f"{app['name']}.cmd"
        p.write_text(f'@echo off\r\nwsl -d LinuxLauncher-Debian -- sh -lc "{app["launch"]}"\r\n', encoding="utf-8")
        return p
