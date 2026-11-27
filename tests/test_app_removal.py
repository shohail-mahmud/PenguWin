"""No real WSL changes. Preview, safety checks, and deletion use fake subprocesses."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import app_removal as ar
from core.local_apps import save_entries,load_entries

class Backend:
    distro='LinuxLauncher-Debian'
    def __init__(self,d): self.download_dir=Path(d)/'downloads'
    def _require_owned(self): pass

def output(text='',code=0,err=''): return SimpleNamespace(returncode=code,stdout=text,stderr=err)
ENTRY={'kind':'desktop','name':'VLC media player','target':'/usr/share/applications/vlc.desktop'}

def test_preview_and_remove():
    with TemporaryDirectory() as d:
        b=Backend(d); calls=[]
        def run(distro, cmd, **kwargs):
            calls.append(cmd)
            if 'dpkg-query' in cmd: return output('vlc: /usr/share/applications/vlc.desktop\n')
            if 'apt-get -s' in cmd: return output('Remv vlc [1.0]\nRemv vlc-plugin-extra [1.0]\n')
            if 'apt-get -y' in cmd: return output('removed')
            raise AssertionError(cmd)
        with patch.object(ar.pw,'wsl_run',side_effect=run):
            plan=ar.preview(b,ENTRY)
            assert plan['removals']==['vlc','vlc-plugin-extra']
            assert not any('apt-get -y' in x for x in calls)
            ar.execute(b,plan,status=lambda x:None)
        assert sum('apt-get -y' in x for x in calls)==1
        assert all('autoremove' not in x and 'purge' not in x for x in calls)

def test_changed_plan_refuses():
    with TemporaryDirectory() as d:
        b=Backend(d);calls=[]; counter=[0]
        def run(distro,cmd,**kw):
            calls.append(cmd)
            if 'dpkg-query' in cmd: return output('vlc: /usr/share/applications/vlc.desktop\n')
            if 'apt-get -s' in cmd:
                counter[0]+=1
                return output('Remv vlc [1]\n' + ('Remv other-app [1]\n' if counter[0]>1 else ''))
            raise AssertionError('should not modify')
        with patch.object(ar.pw,'wsl_run',side_effect=run):
            plan=ar.preview(b,ENTRY)
            try: ar.execute(b,plan,status=lambda _:None)
            except RuntimeError as e: assert 'plan changed' in str(e)
            else: raise AssertionError('changed plan must stop')
        assert not any('apt-get -y' in x for x in calls)

def test_protected_and_ambiguous():
    with TemporaryDirectory() as d:
        b=Backend(d)
        with patch.object(ar.pw,'wsl_run',return_value=output('Remv vlc [1]\nRemv sudo [1]\n')):
            try: ar.apt_plan(b,'vlc')
            except RuntimeError as e: assert 'protected' in str(e)
            else: raise AssertionError('protected runtime must not be removed')
        with patch.object(ar.pw,'wsl_run',return_value=output('one, two: /usr/share/applications/vlc.desktop\n')):
            try: ar.package_for(b,ENTRY['target'])
            except RuntimeError: pass
            else: raise AssertionError('ambiguous ownership must stop')
        with patch.object(ar.pw,'wsl_run',return_value=output('Remv vlc [1]\nInst surprise (2)\n')):
            try: ar.apt_plan(b,'vlc')
            except RuntimeError: pass
            else: raise AssertionError('install during removal must stop')

def test_appimage_only_tracked_and_guarded():
    with TemporaryDirectory() as d:
        b=Backend(d); b.download_dir.parent.mkdir(exist_ok=True)
        target='/home/penguwin/.local/share/penguwin/apps/' + 'a'*32 + '.AppImage'
        entry={'kind':'appimage','name':'demo','target':target};save_entries(b,[entry]);calls=[]
        def run(distro,cmd,**kw): calls.append((cmd,kw.get('user')));return output()
        with patch.object(ar.pw,'wsl_run',side_effect=run):
            plan=ar.preview(b,entry); ar.execute(b,plan,status=lambda _:None)
        assert load_entries(b)==[] and all(user=='penguwin' for cmd,user in calls)
        assert 'test ! -L /home/penguwin/.local/share/penguwin/apps' in calls[-1][0]
        assert 'rm -- ' in calls[-1][0]
        try: ar.preview(b,entry)
        except RuntimeError: pass
        else: raise AssertionError('untracked app must stop')

if __name__=='__main__':
    for t in (test_preview_and_remove,test_changed_plan_refuses,test_protected_and_ambiguous,test_appimage_only_tracked_and_guarded): t();print('PASS',t.__name__)
