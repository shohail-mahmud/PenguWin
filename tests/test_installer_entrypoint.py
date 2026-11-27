"""Test uninstall entrypoint with a fake backend, never real WSL."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import main

class Backend:
    def __init__(self, fail=False): self.calls=0; self.fail=fail
    def remove_distro(self, *, status):
        self.calls += 1
        if self.fail: raise RuntimeError('ownership refused')

def test_success():
    b=Backend()
    with patch.object(main,'os',SimpleNamespace(name='nt')), patch.object(main.config,'active_source',return_value={}), patch.object(main.config,'user_data_path',return_value=Path('/safe/test')), patch.object(main,'WindowsWslBackend',return_value=b):
        assert main.main(['--remove-owned-data']) == 0
    assert b.calls == 1

def test_failure_stops_uninstall():
    b=Backend(True)
    with patch.object(main,'os',SimpleNamespace(name='nt')), patch.object(main.config,'active_source',return_value={}), patch.object(main.config,'user_data_path',return_value=Path('/safe/test')), patch.object(main,'WindowsWslBackend',return_value=b), patch.object(main.messagebox,'showerror') as alert:
        assert main.main(['--remove-owned-data']) == 1
    assert b.calls == 1 and 'ownership refused' in alert.call_args.args[1]

if __name__=='__main__':
    for t in (test_success,test_failure_stops_uninstall): t(); print('PASS',t.__name__)
