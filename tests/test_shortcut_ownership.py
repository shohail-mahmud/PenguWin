"""Shortcut ownership: only unchanged installer-created files may be removed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import shortcut_ownership as so

class Key:
    def __enter__(self): return self
    def __exit__(self,*args): pass

class FakeRegistry:
    HKEY_CURRENT_USER=1; KEY_SET_VALUE=2; KEY_QUERY_VALUE=4; KEY_WOW64_64KEY=8; REG_SZ=1
    def __init__(self): self.values={}
    def OpenKey(self,*args): return Key()
    def SetValueEx(self,key,name,unused,typ,value): self.values[name]=value
    def QueryValueEx(self,key,name):
        if name not in self.values: raise FileNotFoundError(name)
        return self.values[name],1

def test_replaced_shortcut_refused():
    fake=FakeRegistry()
    with TemporaryDirectory() as d, patch.dict(sys.modules,{'winreg':fake}):
        p=Path(d)/'PenguWin.lnk'; p.write_bytes(b'created by installer')
        with patch.object(so,'shortcut_path',return_value=p):
            assert not so.matches('desktop')
            so.record('desktop'); assert so.matches('desktop')
            p.write_bytes(b'user replaced this shortcut')
            assert not so.matches('desktop')
            p.unlink(); assert not so.matches('desktop')

def test_symlink_refused():
    with TemporaryDirectory() as d:
        target=Path(d)/'other';target.write_bytes(b'keep');link=Path(d)/'PenguWin.lnk';link.symlink_to(target)
        try: so.digest(link)
        except ValueError: pass
        else: raise AssertionError('symlink should not be tracked')

if __name__=='__main__':
    for t in (test_replaced_shortcut_refused,test_symlink_refused): t(); print('PASS',t.__name__)
