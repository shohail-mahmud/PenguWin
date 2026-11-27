"""Destructive integration test in disposable Debian chroot ONLY.

Requires PENGUWIN_TEST_ROOT and PENGUWIN_DESTRUCTIVE_TEST=YES, mounted /dev,
/proc, /sys and an X display at :137. Installs Mousepad in the chroot.
"""
import base64,os,subprocess,sys,tempfile,time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from main import LauncherApp
from core import config,desktop_apps,local_apps
from core.backend import MockBackend
root=Path(os.environ.get('PENGUWIN_TEST_ROOT','/nonexistent')).resolve()
if not (root/'etc/debian_version').is_file() or str(root) in ('/','/home/user') or os.environ.get('PENGUWIN_DESTRUCTIVE_TEST')!='YES':
    raise SystemExit('Refusing: requires explicit disposable Debian chroot')

def run(cmd,user='root',stdin=None,timeout=600):
    prefix=['sudo','-n','chroot']
    if user=='penguwin':prefix+=['--userspec=1000:1000','--groups=27']
    prefix += [str(root),'env','HOME=/home/penguwin' if user=='penguwin' else 'HOME=/root','DISPLAY=:137','DEBIAN_FRONTEND=noninteractive']
    p=subprocess.run(prefix+cmd,input=stdin,text=True,capture_output=True,timeout=timeout)
    if p.returncode: raise RuntimeError(f'{cmd!r}: {p.returncode}\n{p.stdout[-2500:]}\n{p.stderr[-2500:]}')
    return p

def wsl_run(distro,script,*,user='root',timeout=900):
    assert distro=='LinuxLauncher-Debian'
    return run(['sh','-s'],user=user,stdin=script+'\n',timeout=timeout)

def launch(distro,args):
    assert distro=='LinuxLauncher-Debian' and args==['mousepad']
    errors=tempfile.TemporaryFile(mode='w+b')
    p=subprocess.Popen(['sudo','-n','chroot','--userspec=1000:1000','--groups=27',str(root),
                        'env','HOME=/home/penguwin','DISPLAY=:137',*args],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=errors)
    p.pengu_errors=errors
    return p

# Reuses the disposable account created by manual_sudo_workflow.
run(['sudo','-S','apt-get','install','-y','--no-install-recommends','mousepad'],user='penguwin',stdin='test-pengu-only\n')
print('TEST: installed Mousepad via sudo',flush=True)
backend=SimpleNamespace(name='wsl2',distro='LinuxLauncher-Debian',_require_owned=lambda:None,distro_installed=lambda:True)
with patch.object(desktop_apps.pw,'wsl_run',side_effect=wsl_run), patch.object(local_apps.pw,'wsl_launch_app',side_effect=launch) as launcher:
    apps=desktop_apps.discover(backend)
    entry=next(e for e in apps if e['name']=='Mousepad')
    assert not any(e['name']=='Text Editor Settings' for e in apps)
    assert base64.b64decode(entry['icon_data']).startswith(b'\x89PNG')
    print('TEST: detected Mousepad and real logo',flush=True)
    b=MockBackend();b._distro=True
    ui=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
    ui.geometry('760x480');ui.local_entries=[entry];ui._render_apps();ui.update();ui.backend=backend
    tile=ui.list_frame.winfo_children()[0]
    label=next(w for w in tile.winfo_children() if w.winfo_class()=='Label')
    for t in (1000,1100):
        label.event_generate('<ButtonPress-1>',x=3,y=3,time=t)
        label.event_generate('<ButtonRelease-1>',x=3,y=3,time=t+10)
        ui.update()
    assert launcher.call_count==1 and launcher.call_args.args[1]==['mousepad']
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        ui.update()
        windows=subprocess.run(['xwininfo','-root','-tree','-display',':137'],capture_output=True,text=True).stdout
        if 'mousepad' in windows.lower():break
        time.sleep(.2)
    else:raise RuntimeError('Mousepad did not appear on the X display')
    print('PASS double-click in PenguWin -> Mousepad editor window with real logo',flush=True)
    for task in ui.tk.call('after','info'):ui.after_cancel(task)
    ui.destroy()
