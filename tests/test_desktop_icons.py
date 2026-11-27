"""Desktop icon resolution is bounded, optional, and non-root."""
import base64,sys,subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import desktop_apps as d

def record(path, body):
    return base64.b64encode(path.encode()).decode()+'\t'+base64.b64encode(body.encode()).decode()+'\n'

def test_icons_and_bad_input():
    desktop=record('/usr/share/applications/good.desktop','[Desktop Entry]\nType=Application\nName=Good\nExec=good\nIcon=good-app\n')
    desktop+=record('/usr/share/applications/bad.desktop','[Desktop Entry]\nType=Application\nName=Bad\nExec=bad\nIcon=../../etc/passwd\n')
    png=(Path(__file__).resolve().parent.parent/'assets/brand/penguwin.png').read_bytes()
    data=base64.b64encode(png).decode()
    backend=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
    calls=[]
    def fake(distro,cmd,**kw):
        calls.append((cmd,kw))
        if len(calls)==1:return SimpleNamespace(returncode=0,stdout=desktop,stderr='')
        assert 'good-app' in cmd and 'passwd' not in cmd
        return SimpleNamespace(returncode=0,stdout='invalidline\ngood-app\tpng\t'+data+'\n',stderr='')
    with patch.object(d.pw,'wsl_run',side_effect=fake):
        entries=d.discover(backend)
    byname={e['name']:e for e in entries}
    assert byname['Good']['icon_data']==data and 'icon_data' not in byname['Bad']
    assert all(kw['user']=='penguwin' for _,kw in calls)

def test_optional_icon_timeout():
    text=record('/usr/share/applications/demo.desktop','[Desktop Entry]\nType=Application\nName=Demo\nExec=demo\nIcon=demo\n')
    b=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
    with patch.object(d.pw,'wsl_run',side_effect=[SimpleNamespace(returncode=0,stdout=text,stderr=''),subprocess.TimeoutExpired('wsl',120)]):
        assert d.discover(b)[0]['name']=='Demo'

if __name__=='__main__':
    for t in (test_icons_and_bad_input,test_optional_icon_timeout): t();print('PASS',t.__name__)
