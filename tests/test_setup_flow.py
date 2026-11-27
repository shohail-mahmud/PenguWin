"""Offline setup orchestration tests. They do not modify Windows."""
import hashlib
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.setup_flow import ensure_debian, RestartRequired

PAYLOAD = b'debian-test-image'

class Backend:
    distro = 'LinuxLauncher-Debian'
    def __init__(self, directory, events):
        self.download_dir = Path(directory) / 'LinuxLauncher' / 'downloads' 
        self.source = {'id':'test','compression':'gz','url':'https://debian.org/test', 'sha256':hashlib.sha256(PAYLOAD).hexdigest()}
        self.events = events
        self.installed = False
    def distro_installed(self): return self.installed
    def _apt(self, cmd, status): self.events.append('apt ' + cmd)

class Host:
    def __init__(self, events, states, result=0):
        self.events, self.states, self.result = events, iter(states), result
        self.registration = None
    def check_wsl(self):
        self.events.append('check'); return next(self.states), ''
    def install_wsl(self):
        self.events.append('elevate'); return self.result
    def import_distro(self, *args):
        self.events.append('import'); self.registration = str(args[1]); return SimpleNamespace(returncode=0, stderr='', stdout='')
    def get_registration(self, distro): return self.registration
    def ensure_unprivileged_user(self, distro): self.events.append('nonroot')
    def schedule_resume(self): self.events.append('resume-on-login')
    def clear_resume(self): self.events.append('clear-resume')

def fake_download(url, path, **kwargs):
    EVENTS.append('download')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(PAYLOAD)
    return Path(path)

EVENTS = []

def execute(states, result=0):
    EVENTS.clear()
    with tempfile.TemporaryDirectory() as d:
        b = Backend(d, EVENTS)
        h = Host(EVENTS, states, result)
        with patch('core.setup_flow.download', fake_download):
            try:
                ensure_debian(b, h, progress=lambda *x: None, status=lambda x: None)
                return 'success', EVENTS.copy()
            except RestartRequired:
                return 'restart', EVENTS.copy()
            except RuntimeError:
                return 'failure', EVENTS.copy()

def test_ready_skips_admin():
    state, events = execute([True])
    assert state == 'success' and events[:3] == ['download', 'check', 'import']
    assert 'elevate' not in events and events[-1] == 'clear-resume'

def test_restart_after_successful_wsl_install():
    state, events = execute([False], 0)
    assert state == 'restart' and events[:3] == ['download', 'check', 'elevate']
    assert events[-1] == 'resume-on-login' and 'import' not in events

def test_restart_defers_import():
    state, events = execute([False, False], 3010)
    assert state == 'restart' and events[-1] == 'resume-on-login' and 'import' not in events

def test_declined_admin_stops():
    state, events = execute([False], 1)
    assert state == 'failure' and 'import' not in events and 'resume-on-login' not in events

def test_existing_unowned_distribution_stops_before_download():
    EVENTS.clear()
    with tempfile.TemporaryDirectory() as d:
        b = Backend(d, EVENTS)
        h = Host(EVENTS, [True])
        h.registration = str(Path(d) / 'unrelated')
        with patch('core.setup_flow.download', fake_download):
            try:
                ensure_debian(b, h, progress=lambda *x: None, status=lambda x: None)
            except RuntimeError:
                pass
            else:
                raise AssertionError('unowned existing distribution must stop setup')
        assert not EVENTS and not b.download_dir.parent.exists()

def test_resume_reuses_download_after_restart():
    EVENTS.clear()
    with tempfile.TemporaryDirectory() as d:
        b = Backend(d, EVENTS)
        first = Host(EVENTS, [False], 0)
        with patch('core.setup_flow.download', fake_download):
            try:
                ensure_debian(b, first, progress=lambda *x: None, status=lambda x: None)
            except RestartRequired:
                pass
            else:
                raise AssertionError('expected restart')
            next_host = Host(EVENTS, [True])
            ensure_debian(b, next_host, progress=lambda *x: None, status=lambda x: None)
        assert EVENTS.count('download') == 1
        assert 'resume-on-login' in EVENTS and 'import' in EVENTS
        assert (b.download_dir.parent / 'penguwin-ready.json').is_file()

def test_existing_owned_debian_never_redownloads():
    from core.uninstall import mark_new_data_directory
    from core.ownership import record_ownership, install_location
    EVENTS.clear()
    with tempfile.TemporaryDirectory() as d:
        b=Backend(d,EVENTS);h=Host(EVENTS,[True])
        mark_new_data_directory(b.download_dir.parent)
        record_ownership(b)
        h.registration=str(install_location(b))
        with patch('core.setup_flow.download', side_effect=AssertionError('unexpected Debian download')):
            ensure_debian(b,h,progress=lambda *x:None,status=lambda x:None)
        assert 'import' not in EVENTS and 'nonroot' in EVENTS
        assert (b.download_dir.parent/'penguwin-ready.json').is_file()


def test_existing_registration_disappears_without_import():
    from core.uninstall import mark_new_data_directory
    from core.ownership import record_ownership, install_location
    EVENTS.clear()
    with tempfile.TemporaryDirectory() as d:
        b=Backend(d,EVENTS);h=Host(EVENTS,[True])
        mark_new_data_directory(b.download_dir.parent)
        record_ownership(b)
        with patch.object(h,'get_registration',side_effect=[str(install_location(b)),None]), patch('core.setup_flow.download',side_effect=AssertionError('must not download')):
            try: ensure_debian(b,h,progress=lambda *x:None,status=lambda x:None)
            except RuntimeError as err: assert 'changed during setup' in str(err)
            else: raise AssertionError('must stop if registration disappears')
        assert 'import' not in EVENTS

if __name__ == '__main__':
    for test in [test_ready_skips_admin, test_restart_after_successful_wsl_install, test_restart_defers_import, test_declined_admin_stops, test_existing_unowned_distribution_stops_before_download, test_resume_reuses_download_after_restart, test_existing_owned_debian_never_redownloads, test_existing_registration_disappears_without_import]:
        test(); print('PASS', test.__name__)
