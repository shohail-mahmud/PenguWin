"""Early-launch diagnostics and GUI error handling."""
from pathlib import Path
import sys,subprocess,tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from core import platform_win as p, config
from core.backend import MockBackend
from main import LauncherApp

def test_early_errors_and_slow_app():
    errors=tempfile.TemporaryFile(mode='w+b')
    proc=subprocess.Popen([sys.executable,'-c','import sys; print("display error",file=sys.stderr); sys.exit(3)'],stderr=errors)
    proc.pengu_errors=errors
    rc,text=p.wait_launch(proc,timeout=5)
    assert rc==3 and 'display error' in text and errors.closed
    errors=tempfile.TemporaryFile(mode='w+b')
    proc=subprocess.Popen([sys.executable,'-c','import sys,time;print("runtime warning",file=sys.stderr,flush=True);time.sleep(5)'],stderr=errors)
    proc.pengu_errors=errors
    try:
        rc, details = p.wait_launch(proc,timeout=.2)
        assert rc is None and 'runtime warning' in details
        assert proc.poll() is None, 'slow app must not be killed'
    finally:
        proc.terminate();proc.wait(timeout=5)
    assert errors.closed
    print('PASS early diagnostics and no termination of slow starts')

def test_ui_error():
    b=MockBackend();b._distro=True
    app=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
    app.q.put(('launch_result',('Mousepad',1,'display unavailable')))
    with patch('main.messagebox.showerror') as err:
        app._pump();app.update()
    assert err.called and app.activity_visible and 'display unavailable' in app.log.get('1.0','end')
    for task in app.tk.call('after','info'):app.after_cancel(task)
    app.destroy();print('PASS launch error is visible in activity log')

if __name__=='__main__':test_early_errors_and_slow_app();test_ui_error()
