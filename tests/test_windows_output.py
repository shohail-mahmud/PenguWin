"""WSL output decoding tests using simulated subprocess results."""
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.platform_win import decode_windows_output, run


def test_utf16_without_bom():
    message = 'wsl: Please restart Windows before continuing.\r\n'
    assert decode_windows_output(message.encode('utf-16-le')) == message


def test_utf16_bom():
    message = 'WSL setup failed.\r\n'
    assert decode_windows_output(message.encode('utf-16')) == message


def test_utf8():
    message = 'Debian update complete.\n'
    assert decode_windows_output(message.encode('utf-8')) == message


def test_wsl_error_not_truncated():
    error = 'wsl: A required component is not installed.\r\nError code: 0x800701bc\r\n'
    result = subprocess.CompletedProcess(['wsl'], 1, b'', error.encode('utf-16-le'))
    with patch('core.platform_win.subprocess.run', return_value=result):
        decoded = run(['wsl'])
    assert decoded.returncode == 1 and decoded.stderr == error and '\x00' not in decoded.stderr


if __name__ == '__main__':
    for test in [test_utf16_without_bom, test_utf16_bom, test_utf8, test_wsl_error_not_truncated]:
        test(); print('PASS', test.__name__)
