"""Local app operations with a fake WSL, not a real Windows test."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import local_apps as la

class Backend:
    distro = 'LinuxLauncher-Debian'
    def __init__(self, path): self.download_dir = Path(path) / 'downloads'
    def _require_owned(self): pass

def test_deb_import():
    with TemporaryDirectory() as d:
        b=Backend(d); f=Path(d)/'my app.deb'; f.write_bytes(b'fake')
        def fake_run(backend, command, **kw):
            commands.append(command)
            if command.startswith('dpkg-deb'): return 'demo-pkg'
            if command.startswith('dpkg-query'): return '/usr/share/applications/demo.desktop\n/usr/bin/demo'
            return 'OK'
        commands=[]; log=[]
        with patch.object(la.pw, 'run', return_value=SimpleNamespace(returncode=0,stdout='/mnt/c/foo.deb\n',stderr='')), patch.object(la,'run_checked', side_effect=fake_run):
            la.install_file(b, f, log.append)
        entries=la.load_entries(b)
        assert entries == [{'kind':'deb','name':'demo','target':'/usr/share/applications/demo.desktop','package':'demo-pkg'}]
        assert 'apt-get install' in commands[1]
        assert not list((Path(d)/'staging').iterdir())
        assert f.exists()

def test_appimage_and_safe_launch():
    with TemporaryDirectory() as d:
        b=Backend(d); f=Path(d)/"I'm an app.AppImage"; f.write_bytes(b'fake')
        with patch.object(la.pw, 'run', return_value=SimpleNamespace(returncode=0,stdout='/mnt/c/path.appimage\n',stderr='')), patch.object(la,'run_checked', return_value='') as inside:
            la.install_file(b, f, lambda _:None)
        entry=la.load_entries(b)[0]
        assert entry['kind']=='appimage' and entry['name']=="I'm an app"
        assert 'install -m 755' in inside.call_args.args[1]
        with patch.object(la.pw,'wsl_launch_app') as spawn:
            la.launch(b,entry)
            assert spawn.call_args.args[1] == [entry['target'], '--appimage-extract-and-run']
        try: la.launch(b, {'kind':'appimage','target':'/tmp/evil;echo bad','name':'x'})
        except ValueError: pass
        else: raise AssertionError('arbitrary target must be refused')

def test_failure_cleans_staged_file():
    with TemporaryDirectory() as d:
        b=Backend(d); f=Path(d)/'x.deb'; f.write_bytes(b'fake')
        with patch.object(la.pw,'run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='conversion error')):
            try: la.install_file(b,f,lambda _:None)
            except RuntimeError as e: assert 'conversion error' in str(e)
            else: raise AssertionError('conversion error must stop')
        assert f.exists() and not list((Path(d)/'staging').iterdir())

if __name__=='__main__':
    for t in (test_deb_import,test_appimage_and_safe_launch,test_failure_cleans_staged_file): t(); print('PASS',t.__name__)
