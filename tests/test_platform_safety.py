"""Tests for WSL commands using fake subprocesses, not a Windows installation."""
import subprocess
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import platform_win as p

def ok(stdout=''):
    return subprocess.CompletedProcess([], 0, stdout, '')

def test_default_nonroot_and_targeted_restart():
    calls=[]
    def run(command, **kwargs):
        calls.append(command)
        return ok('1000\n' if command[-2:] == ['id', '-u'] else '')
    with patch.object(p,'wsl_run',return_value=ok()) as inside, patch.object(p,'run',side_effect=run), patch.object(p,'wsl_exe',return_value='wsl.exe'):
        p.WindowsSetupHost().ensure_unprivileged_user('LinuxLauncher-Debian')
    assert calls[0] == ['wsl.exe','--terminate','LinuxLauncher-Debian']
    assert calls[1] == ['wsl.exe','-d','LinuxLauncher-Debian','--exec','id','-u']
    assert 'penguwin' in inside.call_args.args[1]
    assert all('--shutdown' not in call for call in calls)

def test_root_default_rejected():
    with patch.object(p,'wsl_run',return_value=ok()), patch.object(p,'run',side_effect=[ok(),ok('0\n')]), patch.object(p,'wsl_exe',return_value='wsl.exe'):
        try: p.WindowsSetupHost().ensure_unprivileged_user('LinuxLauncher-Debian')
        except RuntimeError: pass
        else: raise AssertionError('root must be rejected')

def test_app_launch_uses_nonroot():
    with patch.object(p.subprocess,'Popen') as spawn, patch.object(p,'wsl_exe',return_value='wsl.exe'):
        p.wsl_launch_app('LinuxLauncher-Debian',['xeyes'])
    assert spawn.call_args.args[0][:5] == ['wsl.exe','-d','LinuxLauncher-Debian','-u','penguwin']

if __name__ == '__main__':
    for test in [test_default_nonroot_and_targeted_restart,test_root_default_rejected,test_app_launch_uses_nonroot]:
        test(); print('PASS',test.__name__)
