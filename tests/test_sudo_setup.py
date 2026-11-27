"""Simulated sudo configuration; no real groups/passwords are changed."""
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import sudo_setup as su

class Backend:
    distro='LinuxLauncher-Debian'
    def __init__(self): self.commands=[]
    def _require_owned(self): self.commands.append('ownership')
    def _apt(self, arg, status): self.commands.append('apt '+arg)

def test_password_then_group():
    b=Backend(); proc=SimpleNamespace(wait=lambda:0); statuses=[]
    with patch.object(su.pw,'is_windows',return_value=True), patch.object(su.subprocess,'Popen',return_value=proc) as spawn, patch.object(su.pw,'wsl_run',return_value=subprocess.CompletedProcess([],0,'penguwin sudo\n','')) as inside:
        su.enable_sudo(b,status=statuses.append)
    assert spawn.call_args.kwargs['creationflags'] == 0x10
    assert 'passwd' in spawn.call_args.args[0][-2]
    assert 'usermod -aG sudo' in inside.call_args.args[1]
    assert 'sudo is configured' in statuses[-1].lower()

def test_cancel_does_not_grant_group():
    b=Backend(); proc=SimpleNamespace(wait=lambda:1)
    with patch.object(su.pw,'is_windows',return_value=True), patch.object(su.subprocess,'Popen',return_value=proc), patch.object(su.pw,'wsl_run') as inside:
        try: su.enable_sudo(b,status=lambda x:None)
        except RuntimeError: pass
        else: raise AssertionError('cancel must fail')
    inside.assert_not_called()

if __name__=='__main__':
    for t in (test_password_then_group,test_cancel_does_not_grant_group): t(); print('PASS',t.__name__)
