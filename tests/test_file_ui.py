"""Mock GUI tests: no real apps or WSL are changed."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config
from core.backend import MockBackend
from main import LauncherApp

class FastMock(MockBackend):
    def install_distro(self, *, progress, status): self._distro=True; status('Ready.')

def texts(widget):
    try: text = str(widget.cget('text'))
    except Exception: text=''
    return [text] + [v for child in widget.winfo_children() for v in texts(child)]

def test_file_flow():
    b=FastMock()
    with patch('main.filedialog.askopenfilename',return_value='/tmp/myapp.deb'), patch('main.messagebox.askyesno',side_effect=[True,True]):
        app=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
        assert '  + Add app file' in texts(app)
        assert 'CATEGORIES' not in texts(app)
        app.after(50,app.on_add_file)
        app.after(800,app.quit)
        app.mainloop()
        assert b.distro_installed() and app.local_entries[0]['name']=='myapp'
        app.toggle_activity(); app.update()
        assert int(app.log.winfo_height()) > 25
        app.copy_log()
        assert 'Ready.' in app.clipboard_get()
        for task in app.tk.call('after','info'): app.after_cancel(task)
        app.destroy()
    print('PASS file choice, mock setup, readable and copyable activity log')

if __name__=='__main__': test_file_flow()
