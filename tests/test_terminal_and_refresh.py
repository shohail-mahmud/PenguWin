"""Test targeted Linux terminal and refresh requests during a scan."""
import sys,threading,time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from main import LauncherApp
from core.backend import MockBackend
from core import config, desktop_apps

def app_create():
    b=MockBackend();b._distro=True
    return LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)

def close(app):
    for task in app.tk.call('after','info'): app.after_cancel(task)
    app.destroy()

def test_terminal():
    app=app_create()
    checks=[]
    app.backend=SimpleNamespace(name='wsl2',distro='LinuxLauncher-Debian',distro_installed=lambda:True,_require_owned=lambda:checks.append(True))
    with patch('main.subprocess.Popen') as spawn, patch('core.platform_win.wsl_exe',return_value='wsl.exe'):
        app.open_linux_terminal()
    assert checks and spawn.call_args.args[0]==['wsl.exe','-d','LinuxLauncher-Debian','-u','penguwin']
    assert spawn.call_args.kwargs['creationflags']==0x10
    close(app)
    print('PASS terminal targets verified distro and non-root user')

def test_refresh_during_scan():
    app=app_create(); started=threading.Event();release=threading.Event();calls=[]
    with TemporaryDirectory() as d:
        app.backend=SimpleNamespace(name='wsl2',distro='LinuxLauncher-Debian',download_dir=Path(d)/'downloads',distro_installed=lambda:True)
        first={'kind':'desktop','name':'old','target':'/usr/share/applications/old.desktop'}
        second={'kind':'desktop','name':'new','target':'/usr/share/applications/new.desktop'}
        def scan(_):
            calls.append(1)
            if len(calls)==1:
                started.set();assert release.wait(5);return [first]
            return [second]
        with patch.object(desktop_apps,'discover',side_effect=scan):
            app.refresh_states();assert started.wait(3)
            app.refresh_states();release.set()
            deadline=time.monotonic()+5
            while time.monotonic()<deadline and (len(calls)<2 or app.local_entries!=[second]):
                app.update();time.sleep(.03)
            assert len(calls)==2 and app.local_entries==[second],(calls,app.local_entries)
    close(app)
    print('PASS pending refresh is rescanned after an in-progress scan')

if __name__=='__main__': test_terminal();test_refresh_during_scan()
