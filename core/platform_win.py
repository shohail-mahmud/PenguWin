"""
Thin, dependency-free wrappers around the Windows pieces we need.

Everything here is isolated in one file on purpose: you can drop this whole
folder into another project and only rewrite this module.

Nothing in here is illegal or redistributes Linux. We only ever call:
  * wsl.exe        (Microsoft's own launcher, bundled with Windows)
  * urllib.request (download from the distributor's OWN servers)
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Basic guards
# ---------------------------------------------------------------------------


def is_windows() -> bool:
    return os.name == "nt"


def is_admin() -> bool:
    """True if the current process is elevated."""
    if not is_windows():
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def decode_windows_output(data: bytes | str | None) -> str:
    """Decode both WSL's UTF-16 output and ordinary UTF-8 command output.

    WSL commonly emits UTF-16LE without a BOM. Treating it as UTF-8 leaves
    embedded NULs, which truncates Windows Tk message boxes after one letter.
    """
    if data is None:
        return ""
    if isinstance(data, str):
        return data.replace("\x00", "")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace").replace("\x00", "")
    if len(data) >= 2 and len(data) % 2 == 0 and (
        data.count(b"\x00") >= max(1, len(data) // 8) or b"\r\x00\n\x00" in data
    ):
        return data.decode("utf-16-le", errors="replace").replace("\x00", "")
    try:
        return data.decode("utf-8-sig").replace("\x00", "")
    except UnicodeDecodeError:
        try:
            return data.decode("mbcs", errors="replace").replace("\x00", "")
        except LookupError:
            return data.decode("utf-8", errors="replace").replace("\x00", "")


def run(cmd: list[str], *, timeout: int | None = 120, input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    """Run a command without a console flash and decode captured output."""
    kwargs: dict = {"capture_output": True, "timeout": timeout}
    if input_bytes is not None:
        kwargs["input"] = input_bytes
    if is_windows():
        kwargs["creationflags"] = 0x08000000
    p = subprocess.run(cmd, **kwargs)
    return subprocess.CompletedProcess(p.args, p.returncode,
                                       decode_windows_output(p.stdout),
                                       decode_windows_output(p.stderr))


# ---------------------------------------------------------------------------
# wsl.exe helpers
# ---------------------------------------------------------------------------


def wsl_exe() -> str:
    """Absolute path to wsl.exe (avoids PATH hijacking)."""
    if not is_windows():
        return "wsl"
    path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe"
    return str(path)


def wsl_available() -> bool:
    return bool(shutil.which("wsl") or Path(wsl_exe()).exists())


def wsl_version_info() -> tuple[bool, str]:
    """Returns (wsl_installed, raw_text). Uses `wsl --status`."""
    p = run([wsl_exe(), "--status"])
    text = ((p.stdout or "") + (p.stderr or "")).replace("\x00", "")
    if p.returncode == 0 and text.strip():
        return True, text.strip()
    return False, text.strip() or "wsl --status failed"


def wsl_has_wslg() -> bool:
    """
    WSLg ships with modern WSL. `wsl --version` exists only on the
    Microsoft-Store WSL (which always includes WSLg), so it is a good proxy.
    """
    p = run([wsl_exe(), "--version"])
    text = ((p.stdout or "") + (p.stderr or "")).replace("\x00", "").lower()
    return p.returncode == 0 and "wslg" in text


def list_distros() -> list[str]:
    """Installed WSL distros (names only). Handles UTF-16 messy output."""
    if not wsl_available():
        return []
    try:
        p = run([wsl_exe(), "-l", "-q"])
    except (OSError, subprocess.TimeoutExpired):
        return []
    if p.returncode != 0:
        return []
    raw = p.stdout or ""
    names = []
    for line in raw.replace("\x00", "").splitlines():
        line = line.strip().lstrip("*").strip()
        if line and " " not in line:
            names.append(line)
    return names


def distro_exists(name: str) -> bool:
    low = name.lower()
    return any(d.lower() == low for d in list_distros())


def import_distro(name: str, install_dir: str | Path, tarball: str | Path) -> subprocess.CompletedProcess:
    Path(install_dir).mkdir(parents=True, exist_ok=True)
    return run(
        [wsl_exe(), "--import", name, str(Path(install_dir).resolve()), str(Path(tarball).resolve()), "--version", "2"],
        timeout=1800,
    )


def unregister_distro(name: str) -> subprocess.CompletedProcess:
    return run([wsl_exe(), "--unregister", name], timeout=300)


def wsl_run(distro: str, command: str, *, user: str = "root", timeout: int | None = 900):
    """Run a shell command INSIDE the distro. -u root is used because a
    freshly imported distro has no default user configured yet."""
    # Sending the script over stdin avoids wsl.exe command-line quoting and
    # premature expansion of $(...) or shell variables by an outer shell.
    return run([wsl_exe(), "-d", distro, "-u", user, "--exec", "sh", "-s"],
               timeout=timeout, input_bytes=(command + "\n").encode("utf-8"))


def wsl_launch_app(distro: str, arguments: list[str], *, working_dir: str | None = None) -> subprocess.Popen:
    """Launch the app directly inside the named WSL distro, with no shell window.

    Arguments are separate to avoid shell interpretation. A temporary stderr
    stream allows early WSL/gio errors to be reported without pipe deadlocks.
    """
    if not arguments or not isinstance(arguments, list) or not all(isinstance(x, str) and x and '\x00' not in x for x in arguments):
        raise ValueError('Invalid Linux application command')
    errors = tempfile.TemporaryFile(mode='w+b')
    kwargs: dict = {'stdout': subprocess.DEVNULL, 'stderr': errors, 'stdin': subprocess.DEVNULL}
    if is_windows():
        kwargs['creationflags'] = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW, NEW_PROCESS_GROUP
    try:
        command = [wsl_exe(), '-d', distro, '-u', 'penguwin']
        if working_dir:
            command += ['--cd', working_dir]
        proc = subprocess.Popen(command + ['--exec', *arguments], **kwargs)
    except Exception:
        errors.close()
        raise
    proc.pengu_errors = errors
    return proc


def wait_launch(proc, *, timeout=12):
    """Wait briefly for early errors, but never terminate a slow-starting app."""
    errors = proc.pengu_errors
    try:
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            rc = None
        errors.flush()
        errors.seek(0, 2)
        size = errors.tell()
        errors.seek(max(0, size - 8192))
        text = decode_windows_output(errors.read()).strip()
        return rc, text
    finally:
        errors.close()


def set_default_user(distro: str, username: str) -> subprocess.CompletedProcess:
    """Register a non-root default user (needed by some apps that refuse root)."""
    import re
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*", username):
        raise ValueError("Invalid Linux user name")
    return wsl_run(distro, f'id -u {username} >/dev/null 2>&1 || /usr/sbin/useradd -m -s /bin/bash {username}', timeout=300)


def write_wslconfig_snippet() -> str:
    """Content the user may want in %UserProfile%\\.wslconfig (we never edit it silently)."""
    return (
        "# Optional: tune the Linux VM. Save as %UserProfile%\\.wslconfig\n"
        "[wsl2]\n"
        "memory=2GB\n"
        "processors=2\n"
        "guiApplications=true\n"
        "localhostForwarding=true\n"
    )


if __name__ == "__main__":  # tiny self-check
    print("windows:", is_windows())
    print("admin:", is_admin())
    print("wsl found:", wsl_available())
    if wsl_available():
        print("distros:", list_distros())
    sys.exit(0)


class WindowsSetupHost:
    """Windows-only adapter for the staged setup process."""
    def check_wsl(self):
        if not wsl_available():
            return False, 'WSL is not available.'
        ok, info = wsl_version_info()
        return (True, 'WSL is ready.') if ok and wsl_has_wslg() else (False, info)

    def install_wsl(self):
        # Windows owns the UAC dialog. No user-controlled text is evaluated.
        # The child is elevated, not the GUI or Debian apps.
        command = '--update' if wsl_available() and wsl_version_info()[0] else '--install'
        arguments = "'--update'" if command == '--update' else "'--install','--no-distribution'"
        script = r'''$ErrorActionPreference = 'Stop'
try {
  $wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
  $p = Start-Process -FilePath $wsl -ArgumentList __ARGS__ -Verb RunAs -Wait -PassThru
  if ($p.ExitCode -ne 0) { exit $p.ExitCode }
  exit 0
} catch { Write-Error $_; exit 1 }'''.replace('__ARGS__', arguments)
        p = run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], timeout=1800)
        return p.returncode

    def import_distro(self, name, target, image):
        return import_distro(name, target, image)

    def unregister_distro(self, distro):
        return unregister_distro(distro)

    def get_registration(self, distro):
        # Query the actual WSL registry, not a possibly failed wsl -l command.
        import winreg
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Lxss')
        except FileNotFoundError:
            return None
        found = []
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, i)
                with winreg.OpenKey(key, name) as entry:
                    try:
                        registered = winreg.QueryValueEx(entry, 'DistributionName')[0]
                    except FileNotFoundError:
                        continue
                    if registered.lower() == distro.lower():
                        try:
                            found.append(winreg.QueryValueEx(entry, 'BasePath')[0])
                        except FileNotFoundError as e:
                            raise RuntimeError('A matching WSL registration has no base path. Refusing automatic changes.') from e
        if len(found) > 1:
            raise RuntimeError('Multiple matching WSL registrations. Refusing automatic changes.')
        return found[0] if found else None

    def ensure_unprivileged_user(self, distro):
        # WSL imports otherwise default to root, including WSLg shortcuts.
        # Only edit this verified-owned distro. Do not overwrite an existing
        # different user setting; fail closed instead.
        script = r"""set -e
id -u penguwin >/dev/null 2>&1 || /usr/sbin/useradd -m -s /bin/bash penguwin
test "$(id -u penguwin)" -gt 0
conf=/etc/wsl.conf
if test -f "$conf" && grep -qiE '^[[:space:]]*\[user\][[:space:]]*$' "$conf"; then
  awk 'BEGIN {section=""; found=0; bad=0}
       /^[[:space:]]*\[/ {section=tolower($0); gsub(/[[:space:]]/, "", section)}
       section=="[user]" && /^[[:space:]]*default[[:space:]]*=/ {
           v=tolower($0); gsub(/[[:space:]]/, "", v); found++; if(v!="default=penguwin") bad=1
       }
       END {if(bad || found!=1) exit 1}' "$conf"
else
  printf '\n[user]\ndefault=penguwin\n' >> "$conf"
fi"""
        p = wsl_run(distro, script)
        if p.returncode:
            raise RuntimeError('Could not configure a non-root Linux user safely: ' + (p.stderr or p.stdout))
        # Restart only this distribution so WSL reads wsl.conf. Never shutdown all WSL.
        p = run([wsl_exe(), '--terminate', distro], timeout=120)
        if p.returncode:
            raise RuntimeError('Could not restart the PenguWin Linux instance: ' + (p.stderr or p.stdout))
        p = run([wsl_exe(), '-d', distro, '--exec', 'id', '-u'], timeout=120)
        uid = (p.stdout or '').replace('\x00', '').strip()
        if p.returncode or not uid.isdigit() or int(uid) == 0:
            raise RuntimeError('The Linux default user could not be verified as non-root. Setup stopped.')

    def schedule_resume(self):
        import winreg
        from .config import user_data_dir
        import json
        pending = user_data_dir() / 'setup-pending.json'
        command = [sys.executable]
        if not getattr(sys, 'frozen', False):
            command.append(str(Path(__file__).resolve().parent.parent / 'main.py'))
        command.append('--resume-setup')
        value = subprocess.list2cmdline(command)
        key_path = r'Software\Microsoft\Windows\CurrentVersion\RunOnce'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            try:
                old = winreg.QueryValueEx(key, 'LinuxLauncherSetup')[0]
            except FileNotFoundError:
                old = None
            if old is not None and old != value:
                raise RuntimeError('A conflicting setup resume entry exists. Restart and open PenguWin manually.')
            pending.write_text(json.dumps({'resume': True, 'command': value}), encoding='utf-8')
            winreg.SetValueEx(key, 'LinuxLauncherSetup', 0, winreg.REG_SZ, value)

    def clear_resume(self):
        import winreg
        import json
        from .config import user_data_path
        pending = user_data_path() / 'setup-pending.json'
        try:
            expected = json.loads(pending.read_text(encoding='utf-8')).get('command')
        except FileNotFoundError:
            expected = None
        except (ValueError, OSError) as e:
            raise RuntimeError('Cannot safely verify the setup resume entry: ' + str(e)) from e
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\RunOnce', 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
                try:
                    current = winreg.QueryValueEx(key, 'LinuxLauncherSetup')[0]
                except FileNotFoundError:
                    current = None
                if current is not None:
                    if not expected or current != expected:
                        raise RuntimeError('A setup resume entry could not be verified. It was not changed.')
                    winreg.DeleteValue(key, 'LinuxLauncherSetup')
        except FileNotFoundError:
            pass
        pending.unlink(missing_ok=True)
