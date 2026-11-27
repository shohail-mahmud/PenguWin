"""Test WSL command serialization and shell semantics without Windows."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import platform_win as pw

def test_wsl_script_over_stdin():
    script = 'v=inner\nprintf "%s\\n" "$v"\nprintf "%s\\n" "$(printf nested)"'
    with patch.object(pw, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
        pw.wsl_run('LinuxLauncher-Debian', script)
    assert run.call_args.args[0][-3:] == ['--exec', 'sh', '-s']
    assert run.call_args.kwargs['input_bytes'] == (script+'\n').encode('utf-8')
    proc = subprocess.run(['sh','-s'], input=run.call_args.kwargs['input_bytes'], capture_output=True)
    assert proc.returncode == 0 and proc.stdout == b'inner\nnested\n'

def test_direct_launch_has_no_shell_or_console():
    with patch.object(pw.subprocess,'Popen') as spawn, patch.object(pw,'wsl_exe',return_value='wsl.exe'), patch.object(pw,'is_windows',return_value=True):
        proc=pw.wsl_launch_app('LinuxLauncher-Debian', ['gio','launch','/usr/share/applications/A space.desktop'])
        assert spawn.call_args.args[0] == ['wsl.exe','-d','LinuxLauncher-Debian','-u','penguwin','--exec','gio','launch','/usr/share/applications/A space.desktop']
        assert spawn.call_args.kwargs['stdin'] == subprocess.DEVNULL
        assert spawn.call_args.kwargs['creationflags'] & 0x08000000
        proc.pengu_errors.close()

if __name__ == '__main__':
    for t in (test_wsl_script_over_stdin,test_direct_launch_has_no_shell_or_console): t(); print('PASS', t.__name__)
