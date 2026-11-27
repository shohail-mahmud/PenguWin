"""Windows/Wine sanity check of the no-console process and temporary stderr path."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import platform_win as pw
assert os.name=='nt'
pw.wsl_exe=lambda: sys.executable
proc=pw.wsl_launch_app('LinuxLauncher-Debian',['gio','launch','/usr/share/applications/test.desktop'])
rc,text=pw.wait_launch(proc,timeout=30)
assert rc is not None and rc != 0,(rc,text)
print('PASS Windows process creation, error result and temp stderr')
