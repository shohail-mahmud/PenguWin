"""Parse XPM data safely; no evaluation of XPM code or external tools."""
import base64,sys,struct,zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core.xpm_icons import xpm_to_png
from core import desktop_apps

XPM=b'''/* XPM */
static char * icon[] = {
"2 2 2 1",
"  c None",
"+ c #ff0000",
"+ ",
" +"};
'''
def test_png_image():
    png=xpm_to_png(XPM)
    assert png.startswith(b'\x89PNG')
    assert struct.unpack('>II',png[16:24])==(2,2)
    length=struct.unpack('>I',png[33:37])[0]
    raw=zlib.decompress(png[41:41+length])
    assert raw==bytes([0,255,0,0,255,0,0,0,0,0,0,0,0,0,255,0,0,255])
    for bad in (b'not xpm',XPM.replace(b'2 2 2 1',b'9999 2 2 1'),XPM.replace(b'  c None',b'  c strange')):
        try: xpm_to_png(bad)
        except ValueError: pass
        else: raise AssertionError('bad XPM must be rejected')

def test_discover_converts_xpm():
    encode=lambda x:base64.b64encode(x).decode()
    desktop=b'[Desktop Entry]\nType=Application\nName=XTerm\nExec=xterm\nIcon=mini.xterm\n'
    scan=encode(b'/usr/share/applications/debian-xterm.desktop')+'\t'+encode(desktop)+'\n'
    b=SimpleNamespace(distro='LinuxLauncher-Debian',_require_owned=lambda:None)
    output='mini.xterm\txpm\t'+encode(XPM)+'\n'
    with patch.object(desktop_apps.pw,'wsl_run',side_effect=[SimpleNamespace(returncode=0,stdout=scan),SimpleNamespace(returncode=0,stdout=output)]):
        entries=desktop_apps.discover(b)
    assert base64.b64decode(entries[0]['icon_data']).startswith(b'\x89PNG')

if __name__=='__main__':
    for t in (test_png_image,test_discover_converts_xpm): t();print('PASS',t.__name__)
