"""Regression tests for small windows, app scrolling and adjustable log."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from main import LauncherApp
from core.backend import MockBackend
from core import config


def test_small_window_and_scroll():
    b=MockBackend(); b._distro=True
    app=LauncherApp(b, {'apps':[], 'categories':[]}, config.sources(), auto_setup=False)
    app.geometry('760x480')
    app.local_entries=[{'name':f'Installed app {i:02d}','kind':'desktop','target':f'/usr/share/applications/{i}.desktop'} for i in range(20)]
    app._render_apps()
    app.update()
    assert app.canvas.winfo_height() >= 70, ('app list too small', app.canvas.winfo_height())
    assert not app.activity_visible
    app.toggle_activity();app.update()
    assert app.log.winfo_height() >= 25, ('log too small', app.log.winfo_height())
    app.log_line('keep this log')
    before=app.canvas.yview()[0]
    label=app.list_frame.winfo_children()[0].winfo_children()[-1]
    label.event_generate('<MouseWheel>',delta=-120)
    app.update()
    assert app.canvas.yview()[0] > before, ('wheel did not scroll', before,app.canvas.yview())
    saved_position=app.canvas.yview()[0]
    app._render_apps(); app.update()
    assert abs(app.canvas.yview()[0] - saved_position) < 0.01
    small=app.canvas.winfo_height()
    app.toggle_activity(); app.update()
    assert app.canvas.winfo_height() > small and not app.activity_visible
    app.toggle_activity(); app.update()
    assert app.activity_visible and 'keep this log' in app.log.get('1.0','end')
    app.toggle_activity(); app.q.put(('error','test error'))
    with patch('main.messagebox.showerror'):
        app._pump(); app.update()
    assert app.activity_visible and 'test error' in app.log.get('1.0','end')
    for task in app.tk.call('after','info'): app.after_cancel(task)
    app.destroy()
    print('PASS small window, mouse wheel, log toggle and error visibility')

if __name__=='__main__': test_small_window_and_scroll()
