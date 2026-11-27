"""Optional destructive integration test, ONLY in a disposable Debian chroot.

Set PENGUWIN_TEST_ROOT to a disposable mounted Debian 13 chroot to run. This
removes/reinstalls xterm, changes the chroot penguwin password and sudo group,
then removes xterm. Never point it at a real installation. Requires passwordless
host sudo, network, Xvfb, xwininfo, and Debian gio, sudo and apt.
"""
import os,sys,subprocess,time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import desktop_apps, local_apps, app_removal

root=Path(os.environ.get('PENGUWIN_TEST_ROOT','/nonexistent')).resolve()
if not (root / 'etc/debian_version').is_file() or str(root) in ('/','/home/user'):
    raise SystemExit('Refusing: provide PENGUWIN_TEST_ROOT pointing to a disposable Debian chroot')
if os.environ.get('PENGUWIN_DESTRUCTIVE_TEST') != 'YES':
    raise SystemExit('Refusing: set PENGUWIN_DESTRUCTIVE_TEST=YES for disposable chroot only')

def run(cmd, *, user='root', env=None, stdin=None, timeout=600):
    prefix=['sudo','-n','chroot']
    if user=='penguwin': prefix+=['--userspec=1000:1000','--groups=27']
    prefix += [str(root),'env','HOME=/home/penguwin' if user=='penguwin' else 'HOME=/root']
    if env:
        prefix += [f'{k}={v}' for k,v in env.items()]
    p=subprocess.run(prefix+cmd,input=stdin,text=True,capture_output=True,timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'{cmd!r}: {p.returncode}\n{p.stdout[-2500:]}\n{p.stderr[-2500:]}')
    return p

def wsl_run(distro,script,*,user='root',timeout=900):
    assert distro=='LinuxLauncher-Debian'
    return run(['sh','-s'],user=user,stdin=script+'\n',timeout=timeout)

def wsl_launch(distro,args):
    assert distro=='LinuxLauncher-Debian'
    p=subprocess.Popen(['sudo','-n','chroot','--userspec=1000:1000','--groups=27',str(root),
                        'env','HOME=/home/penguwin','DISPLAY=:137',*args],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return p

backend=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
# Tests use a local disposable password only, never a user credential.
run(['sh','-c',"printf 'penguwin:test-pengu-only\\n' | chpasswd && usermod -aG sudo penguwin"])
run(['apt-get','-y','remove','xterm'],env={'DEBIAN_FRONTEND':'noninteractive'})
print('TEST: xterm initially removed in disposable chroot',flush=True)
run(['sudo','-S','apt-get','install','-y','--no-install-recommends','xterm'],user='penguwin',stdin='test-pengu-only\n',env={'DEBIAN_FRONTEND':'noninteractive'})
print('TEST: installed xterm via sudo apt as penguwin',flush=True)
with patch.object(desktop_apps.pw,'wsl_run',side_effect=wsl_run), patch.object(local_apps.pw,'wsl_launch_app',side_effect=wsl_launch):
    apps=desktop_apps.discover(backend)
    matches=[a for a in apps if a['target']=='/usr/share/applications/debian-xterm.desktop']
    assert len(matches)==1, apps
    entry=matches[0]
    assert entry.get('icon_data'), 'Expected actual XTerm icon to be retrieved from the Debian package'
    ux=next(a for a in apps if a['name']=='UXTerm')
    assert ux.get('icon_data') == entry['icon_data']
    print('TEST: discovered XTerm and UXTerm with real shared Debian icon',flush=True)
    proc=local_apps.launch(backend,entry)
    for _ in range(40):
        windows=subprocess.run(['xwininfo','-root','-tree','-display',':137'],capture_output=True,text=True).stdout
        if 'xterm' in windows.lower(): break
        time.sleep(.25)
    else: raise RuntimeError('xterm did not appear on the test X display')
    assert proc.poll() is None or proc.returncode==0, proc.stderr.read().decode(errors='replace')
    print('TEST: app appeared on X display via its desktop command',flush=True)
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=10)
    plan=app_removal.preview(backend,entry)
    assert plan['package']=='xterm' and 'xterm' in plan['removals'],plan
    print('TEST: package removal preview',plan['removals'],flush=True)
    app_removal.execute(backend,plan,status=lambda text:print('STATUS',text[-300:],flush=True))
    assert not any(a['target']==entry['target'] for a in desktop_apps.discover(backend))
    print('PASS sudo apt install -> discover -> launch -> review/remove -> rescan',flush=True)
