"""Desktop Exec expansion never passes arguments to a shell."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core.local_apps import desktop_exec_argv,launch
from core import platform_win as pw

def entry(command,**kw):
    return {'kind':'desktop','name':'My App','target':'/usr/share/applications/my app.desktop','exec_line':command,**kw}

def test_commands():
    assert desktop_exec_argv(entry('mousepad %U'))==['mousepad']
    assert desktop_exec_argv(entry('/usr/bin/vlc --started-from-file %U'))==['/usr/bin/vlc','--started-from-file']
    assert desktop_exec_argv(entry('"/path with spaces/app" --name %c --desktop %k --percent 100%%'))==['/path with spaces/app','--name','My App','--desktop','/usr/share/applications/my app.desktop','--percent','100%']
    assert desktop_exec_argv(entry('myapp %i',desktop_icon='some-icon'))==['myapp','--icon','some-icon']
    assert desktop_exec_argv(entry('myapp %i'))==['myapp']
    assert desktop_exec_argv(entry('myapp "%c" --prefix=%f'))==['myapp','My App','--prefix=']
    assert desktop_exec_argv(entry('myapp ; touch /tmp/NO'))==['myapp',';','touch','/tmp/NO']
    for command in ('bad=%f', 'myapp %Q', 'myapp %F-suffix', 'myapp "unterminated', 'myapp %'):
        try: desktop_exec_argv(entry(command))
        except ValueError: pass
        else: raise AssertionError('invalid desktop command was accepted: '+command)

def test_wsl_cwd():
    b=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
    with patch.object(pw,'wsl_launch_app') as spawn:
        launch(b,entry('myapp %F',working_dir='/home/penguwin/My Folder'))
        assert spawn.call_args.args[1]==['myapp']
        assert spawn.call_args.kwargs['working_dir']=='/home/penguwin/My Folder'
    for bad in ('relative','/home/x\n','/tmp/\x00foo'):
        try: launch(b,entry('myapp',working_dir=bad))
        except ValueError: pass
        else: raise AssertionError(bad)

if __name__=='__main__':
    for t in (test_commands,test_wsl_cwd):t();print('PASS',t.__name__)
