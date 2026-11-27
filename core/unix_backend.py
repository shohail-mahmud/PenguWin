"""
LinuxBackend - the same pipeline as the Windows backend, but for *this* machine.

It exists so the project can be tested for real without Windows:

    download (same code, same SHA-256 check)
      -> import  (extract the Debian image into an isolated rootfs)
      -> apt install inside that rootfs (chroot)
      -> launch (window appears on the local X display)

That is the exact analogue of:  wsl --import -> wsl apt -> WSLg window.
It is NOT the shipping backend for Windows users; it is a verification harness
(and a working "Linux mode" if someone wants it).
"""

from __future__ import annotations

from pathlib import Path

from .backend import Backend, AppState
from .downloader import download
import subprocess
import os

SUDO = ["sudo", "-n"]
# /usr/sbin is not always on PATH for non-login shells
_ENV = {"PATH": "/usr/sbin:/sbin:/usr/bin:/bin"}


def _run(cmd: list[str], *, timeout: int = 1800) -> subprocess.CompletedProcess:
    import os

    env = dict(os.environ)
    env["PATH"] = "/usr/sbin:/sbin:" + env.get("PATH", "/usr/bin:/bin")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace", env=env)


class LinuxBackend(Backend):
    name = "linux"

    def __init__(self, source: dict, workdir: Path, display: str = ":99"):
        self.source = source
        self.workdir = Path(workdir)
        self.rootfs = self.workdir / "rootfs"
        self.display = display
        self._mounted: list[str] = []

    # -- helpers -----------------------------------------------------------
    def _sudo(self, cmd: list[str], *, timeout: int = 1800) -> subprocess.CompletedProcess:
        return _run(SUDO + cmd, timeout=timeout)

    def _chroot(self, sh_cmd: str, *, timeout: int = 1800) -> subprocess.CompletedProcess:
        return self._sudo(["chroot", str(self.rootfs), "sh", "-lc", sh_cmd], timeout=timeout)

    def _mounts(self, on: bool) -> None:
        pairs = [("/dev", "dev"), ("/proc", "proc"), ("/sys", "sys")]
        for src, rel in (pairs if on else reversed(pairs)):
            target = self.rootfs / rel
            if on:
                p = self._sudo(["mkdir", "-p", str(target)])
                if p.returncode:
                    raise RuntimeError("mkdir failed: " + p.stderr)
                p = self._sudo(["mount", "--bind", src, str(target)], timeout=60)
                if p.returncode:
                    raise RuntimeError("mount failed: " + p.stderr)
                self._mounted.append(str(target))
            elif str(target) in self._mounted:
                self._sudo(["umount", str(target)], timeout=60)
        if not on:
            self._mounted.clear()

    def _assert_no_mounts(self) -> None:
        # Never recursively delete a rootfs containing bind mounts: doing so
        # could delete files on the host, not just in the test environment.
        base = str(self.rootfs.resolve())
        with open("/proc/self/mountinfo", encoding="utf-8") as f:
            for line in f:
                mountpoint = line.split()[4].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
                if mountpoint == base or mountpoint.startswith(base + "/"):
                    raise RuntimeError(f"Refusing to delete rootfs with active mount: {mountpoint}; close apps and unmount it first.")

    # -- environment -------------------------------------------------------
    def check_environment(self) -> tuple[bool, str]:
        if not _run(["sudo", "-n", "true"], timeout=30).returncode == 0:
            return False, "passwordless sudo is required for the chroot harness."
        import shutil

        for tool in ("tar", "chroot", "gzip"):
            found = shutil.which(tool) or any(
                Path(d, tool).exists() for d in ("/usr/sbin", "/sbin", "/usr/bin", "/bin")
            )
            if not found:
                return False, f"missing tool: {tool}"
        return True, "Local Linux test harness ready (chroot + X display)."

    def distro_installed(self) -> bool:
        return (self.rootfs / "etc" / "debian_version").exists()

    # -- distro ------------------------------------------------------------
    def install_distro(self, *, progress, status) -> None:
        status("Downloading Debian (from debian.org)…")
        suffix = "xz" if self.source.get("compression") == "xz" else "gz"
        image = download(
            self.source["url"],
            self.workdir / "downloads" / f"{self.source['id']}.tar.{suffix}",
            sha256=self.source.get("sha256", ""),
            progress=progress,
            status=status,
        )

        status("Importing Debian image into an isolated rootfs…")
        self._assert_no_mounts()
        self._sudo(["rm", "-rf", str(self.rootfs)])
        self._sudo(["mkdir", "-p", str(self.rootfs)])
        p = self._sudo(["tar", "-xpf", str(image), "-C", str(self.rootfs)], timeout=1800)
        if p.returncode != 0:
            raise RuntimeError("extract failed:\n" + (p.stderr or "")[-2000:])

        status("Preparing the system (apt update)…")
        self._sudo(["cp", "/etc/resolv.conf", str(self.rootfs / "etc" / "resolv.conf")])
        self._mounts(True)
        try:
            p = self._chroot("export DEBIAN_FRONTEND=noninteractive; apt-get update")
            if p.returncode != 0:
                raise RuntimeError("apt-get update failed:\n" + (p.stdout + p.stderr)[-3000:])
        finally:
            self._mounts(False)
        status("Debian rootfs ready.")

    def remove_distro(self, *, status) -> None:
        status("Removing the rootfs…")
        self._mounts(False)
        self._assert_no_mounts()
        self._sudo(["rm", "-rf", str(self.rootfs)])

    # -- apps --------------------------------------------------------------
    def app_state(self, app: dict) -> AppState:
        if not self.distro_installed():
            return AppState(app["id"], detail="Debian rootfs not installed")
        pkgs = " ".join(app["apt"])
        p = self._chroot(f"dpkg-query -W -f='${{Status}}' {pkgs} 2>/dev/null || true", timeout=120)
        installed = "install ok installed" in (p.stdout or "")
        exe = app["launch"].split()[0]
        q = self._chroot(f"pgrep -f {exe!r} >/dev/null 2>&1 && echo RUNNING || echo IDLE", timeout=120)
        return AppState(app["id"], installed=installed, running="RUNNING" in (q.stdout or ""))

    def install_app(self, app: dict, *, status) -> None:
        status(f"Installing {app['name']} with apt (inside the rootfs)…")
        self._mounts(True)
        try:
            p = self._chroot(
                "export DEBIAN_FRONTEND=noninteractive; apt-get update && "
                "apt-get install -y --no-install-recommends " + " ".join(app["apt"]),
                timeout=3000,
            )
        finally:
            self._mounts(False)
        if p.returncode != 0:
            raise RuntimeError(f"apt install failed:\n{(p.stdout + p.stderr)[-3000:]}")
        status(f"{app['name']} installed.")

    def remove_app(self, app: dict, *, status) -> None:
        status(f"Removing {app['name']}…")
        self._mounts(True)
        try:
            self._chroot("export DEBIAN_FRONTEND=noninteractive; apt-get remove -y " + " ".join(app["apt"]))
        finally:
            self._mounts(False)

    def launch_app(self, app: dict) -> None:
        # X11 socket into the chroot == WSLg's display bridge
        xdir = Path("/tmp/.X11-unix")
        target = self.rootfs / "tmp" / ".X11-unix"
        self._sudo(["mkdir", "-p", str(target)])
        self._sudo(["mount", "--bind", str(xdir), str(target)], timeout=60)
        subprocess.Popen(
            SUDO + ["chroot", str(self.rootfs), "env", f"DISPLAY={self.display}", "XAUTHORITY=/dev/null",
                    "sh", "-lc", app["launch"]],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )

    def run_raw(self, command: str, *, timeout: int = 900) -> tuple[int, str]:
        if not self.distro_installed():
            return 1, "rootfs not installed"
        p = self._chroot(command, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def create_shortcut(self, app: dict, *, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / f"{app['name']}.desktop"
        p.write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name={app['name']}\nExec=chroot {self.rootfs} {app['launch']}\n"
            f"Comment={app['summary']}\nTerminal=false\n",
            encoding="utf-8",
        )
        p.chmod(0o755)
        return p
