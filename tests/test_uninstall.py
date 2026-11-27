"""Destructive cleanup is tested only against temporary directories and fake WSL."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.ownership import record_ownership, install_location
from core.uninstall import mark_new_data_directory, uninstall

class Host:
    def __init__(self, registration=None, unregister_code=0, resume_fails=False):
        self.registration = registration
        self.unregister_code = unregister_code
        self.resume_fails = resume_fails
        self.unregistered = []
    def get_registration(self, distro): return self.registration
    def clear_resume(self):
        if self.resume_fails: raise RuntimeError('unverified resume entry')
    def unregister_distro(self, distro):
        self.unregistered.append(distro)
        if self.unregister_code == 0: self.registration = None
        return SimpleNamespace(returncode=self.unregister_code, stderr='test failure', stdout='')

def setup(base):
    root = Path(base) / 'LinuxLauncher'
    backend = SimpleNamespace(download_dir=root / 'downloads', distro='LinuxLauncher-Debian')
    mark_new_data_directory(root)
    (root / 'downloads' / 'distro').mkdir(parents=True)
    (root / 'downloads' / 'distro' / 'test.vhdx').write_bytes(b'test')
    (Path(base) / 'unrelated.txt').write_text('keep')
    record_ownership(backend)
    return root, backend

def test_owned_only():
    with TemporaryDirectory() as d:
        root,b=setup(d); h=Host(str(install_location(b)))
        uninstall(b,h,status=lambda _:None)
        assert not root.exists() and (Path(d)/'unrelated.txt').read_text() == 'keep'
        assert h.unregistered == [b.distro]

def test_collision_refused():
    with TemporaryDirectory() as d:
        root,b=setup(d); h=Host(str(Path(d)/'some-other-distro'))
        try: uninstall(b,h,status=lambda _:None)
        except RuntimeError: pass
        else: raise AssertionError('unowned WSL must be rejected')
        assert root.exists() and not h.unregistered

def test_unknown_legacy_data_refused():
    with TemporaryDirectory() as d:
        root,b=setup(d); (root/'penguwin-data.json').unlink(); h=Host(str(install_location(b)))
        try: uninstall(b,h,status=lambda _:None)
        except RuntimeError: pass
        else: raise AssertionError('unmarked directory must be rejected')
        assert root.exists() and not h.unregistered

def test_unregister_failure_preserves_files():
    with TemporaryDirectory() as d:
        root,b=setup(d); h=Host(str(install_location(b)),unregister_code=1)
        try: uninstall(b,h,status=lambda _:None)
        except RuntimeError: pass
        else: raise AssertionError('unregister failure must stop cleanup')
        assert (root/'downloads/distro/test.vhdx').exists()

def test_symlink_refused_before_unregister():
    with TemporaryDirectory() as d:
        root,b=setup(d); outside=Path(d)/'unrelated.txt'; (root/'linked').symlink_to(outside); h=Host(str(install_location(b)))
        try: uninstall(b,h,status=lambda _:None)
        except RuntimeError: pass
        else: raise AssertionError('links must be rejected')
        assert outside.read_text() == 'keep' and not h.unregistered

def test_resume_conflict_preserves_distribution():
    with TemporaryDirectory() as d:
        root,b=setup(d); h=Host(str(install_location(b)),resume_fails=True)
        try: uninstall(b,h,status=lambda _:None)
        except RuntimeError: pass
        else: raise AssertionError('resume conflict must stop deletion')
        assert root.exists() and not h.unregistered

def test_no_existing_app_data_adoption():
    with TemporaryDirectory() as d:
        root=Path(d)/'LinuxLauncher'; root.mkdir(); (root/'unknown').write_text('keep')
        try: mark_new_data_directory(root)
        except RuntimeError: pass
        else: raise AssertionError('must not adopt unknown files')
        assert (root/'unknown').read_text() == 'keep'

if __name__ == '__main__':
    for test in [test_owned_only, test_collision_refused, test_unknown_legacy_data_refused, test_unregister_failure_preserves_files, test_symlink_refused_before_unregister, test_resume_conflict_preserves_distribution, test_no_existing_app_data_adoption]:
        test(); print('PASS',test.__name__)
