"""GUI regression tests. Run on Linux with xvfb-run -a python3 tests/test_first_run_gui.py."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config
from core.backend import MockBackend
from main import LauncherApp

class FastMock(MockBackend):
    def install_distro(self, *, progress, status):
        self._distro = True
        status('Ready.')
    def install_app(self, app, *, status):
        self._installed.add(app['id'])

def all_text(widget):
    try:
        text = str(widget.cget('text'))
    except Exception:
        text = ''
    return [text] + [x for child in widget.winfo_children() for x in all_text(child)]

def auto_setup():
    backend = FastMock()
    with patch('main.messagebox.askyesno', return_value=True) as consent:
        app = LauncherApp(backend, config.catalog(), config.sources())
        def check():
            assert consent.call_count == 1
            assert backend.distro_installed()
            assert 'Set up Debian' not in all_text(app)
            assert 'PenguWin' in all_text(app)
            assert 'Author: Shohail Mahmud' in app._legal_text()
            app.quit()
        app.after(1300, check)
        app.after(1700, app.quit)
        app.mainloop()
        for task in app.tk.call('after', 'info'):
            app.after_cancel(task)
        app.destroy()
    assert consent.call_count == 1
    assert backend.distro_installed(), 'automatic setup did not complete'
    print('PASS first launch asks consent and sets up without a Debian button')

def retry_after_cancel():
    backend = FastMock()
    with patch('main.filedialog.askopenfilename', return_value='/tmp/test.deb'), patch('main.messagebox.askyesno', side_effect=[False, True, True]) as consent:
        app = LauncherApp(backend, {'apps':[], 'categories':[]}, config.sources())
        def retry():
            assert not backend.distro_installed()
            app.on_add_file()
        def finish():
            assert backend.distro_installed() and app.local_entries[0]['name'] == 'test'
            app.quit()
        app.after(1000, retry)
        app.after(1800, finish)
        app.after(2200, app.quit)
        app.mainloop()
        for task in app.tk.call('after', 'info'):
            app.after_cancel(task)
        app.destroy()
    assert consent.call_count == 3
    assert backend.distro_installed() and app.local_entries[0]['name'] == 'test'
    print('PASS cancelled setup retries when a file is chosen')

if __name__ == '__main__':
    auto_setup()
    retry_after_cancel()
