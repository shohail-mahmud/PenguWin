"""Desktop discovery and launch safety tests without WSL."""
import base64
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import desktop_apps as d, local_apps

def line(path,content):
    return base64.b64encode(path.encode()).decode()+'\t'+base64.b64encode(content.encode()).decode()+'\n'

def test_parse_visible_and_filter():
    raw=line('/usr/share/applications/demo.desktop','[Desktop Entry]\nType=Application\nName=Demo GUI\nExec=demo %U\n')
    raw+=line('/usr/share/applications/hidden.desktop','[Desktop Entry]\nType=Application\nName=Hidden\nExec=hidden\nNoDisplay=true\n')
    raw+=line('/usr/share/applications/term.desktop','[Desktop Entry]\nType=Application\nName=Terminal Only\nExec=vim\nTerminal=true\n')
    raw+=line('/usr/share/applications/drop.desktop','[Desktop Entry]\nType=Application\nName=Drop\nExec=drop\n')
    raw+=line('/home/penguwin/.local/share/applications/drop.desktop','[Desktop Entry]\nHidden=true\n')
    raw+=line('/usr/share/applications/settings.desktop','[Desktop Entry]\nType=Application\nName=Editor Settings\nExec=demo --preferences\nCategories=Settings;X-XFCE-SettingsDialog;\n')
    raw+=line('/tmp/rogue.desktop','[Desktop Entry]\nType=Application\nName=Rogue\nExec=rogue\n')
    result=d.parse_desktops(raw)
    assert result == [{'name':'Demo GUI','kind':'desktop','target':'/usr/share/applications/demo.desktop','exec_line':'demo %U'}],result

def test_launch():
    b=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
    entry={'kind':'desktop','name':'Mousepad','target':'/usr/share/applications/mousepad.desktop','exec_line':'mousepad %U'}
    with patch.object(local_apps.pw,'wsl_launch_app') as spawn:
        local_apps.launch(b,entry)
        assert spawn.call_args.args[1] == ['mousepad']
        assert 'gio' not in spawn.call_args.args[1]
    with patch.object(local_apps.pw,'wsl_launch_app') as spawn:
        local_apps.launch(b,{'kind':'desktop','target':'/usr/share/applications/dbus-only.desktop'})
        assert spawn.call_args.args[1] == ['gio','launch','/usr/share/applications/dbus-only.desktop']
    for path in ('/tmp/evil.desktop','/usr/share/applications/../../tmp/evil.desktop'):
        try: local_apps.launch(b,{'kind':'desktop','target':path})
        except ValueError: pass
        else: raise AssertionError(path)

if __name__=='__main__':
    for t in (test_parse_visible_and_filter,test_launch): t(); print('PASS',t.__name__)
