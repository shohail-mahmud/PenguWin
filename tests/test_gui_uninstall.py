"""Run with xvfb-run. Uses mock backend, deletes no real files."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config
from core.backend import MockBackend
from main import LauncherApp

class FastMock(MockBackend):
    def remove_distro(self, *, status):
        self._distro=False
        status('Simulated removal')

def test_confirmed_uninstall():
    b=FastMock(); b._distro=True
    with patch('main.messagebox.askyesno',return_value=True), patch('main.simpledialog.askstring',return_value='DELETE'), patch('main.messagebox.showinfo') as info:
        app=LauncherApp(b,config.catalog(),config.sources(),auto_setup=False)
        app.after(200,app.on_remove_distro)
        app.after(2000,app.quit)
        app.mainloop()
    assert not b.distro_installed(), 'mock distro should be removed'
    assert info.called and 'settings > installed apps' in info.call_args.args[1].lower()
    print('PASS confirmed uninstall completes and explains Windows app removal')

def test_cancellation_preserves_data():
    b=FastMock(); b._distro=True
    with patch('main.messagebox.askyesno',return_value=True), patch('main.simpledialog.askstring',return_value='cancel'):
        app=LauncherApp(b,config.catalog(),config.sources(),auto_setup=False)
        app.after(200,app.on_remove_distro)
        app.after(600,app.quit)
        app.mainloop()
        for task in app.tk.call('after','info'): app.after_cancel(task)
        app.destroy()
    assert b.distro_installed()
    print('PASS incorrect confirmation does not uninstall')

if __name__=='__main__':
    test_confirmed_uninstall()
    test_cancellation_preserves_data()
