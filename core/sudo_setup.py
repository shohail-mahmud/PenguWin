"""Opt-in sudo configuration for PenguWin's owned Debian instance."""
import subprocess
from . import platform_win as pw


def enable_sudo(backend, *, status):
    backend._require_owned()
    status('Installing sudo from Debian repositories.')
    backend._apt('update', status=status)
    backend._apt('install -y --no-install-recommends sudo', status=status)
    status('A console is opening. Create a Linux password there; it will not be shown while typing.')
    # The password is typed directly into passwd's console, not sent through
    # the GUI, command-line arguments, logs, or a file.
    if not pw.is_windows():
        raise RuntimeError('Interactive sudo setup requires Windows.')
    process = subprocess.Popen([pw.wsl_exe(), '-d', backend.distro, '-u', 'root', '--exec', '/usr/bin/passwd', 'penguwin'], creationflags=0x10)
    code = process.wait()
    if code:
        raise RuntimeError(f'Linux password setup was cancelled or failed (exit {code}). The sudo group was not changed.')
    status('Adding the PenguWin Linux user to the sudo group.')
    backend._require_owned()
    result = pw.wsl_run(backend.distro, '/usr/sbin/usermod -aG sudo penguwin && id -nG penguwin', user='root')
    if result.returncode or 'sudo' not in (result.stdout or '').split():
        raise RuntimeError('Could not verify sudo group membership: ' + (result.stderr or result.stdout or 'unknown error'))
    status('Sudo is configured. Open a NEW Linux terminal and enter your Linux password when sudo asks.')
