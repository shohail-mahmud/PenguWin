"""Tests the tutorial, its invitation, links and optional Windows preference."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config, guide
from core.backend import MockBackend
from main import LauncherApp


def close(app):
    for job in app.tk.call('after', 'info'):
        app.after_cancel(job)
    app.destroy()


def widgets(w):
    return [w] + [v for child in w.winfo_children() for v in widgets(child)]


def test_prompt_and_guide():
    b = MockBackend(); b._distro = True
    with patch('main.guide.guide_dismissed', return_value=False), patch('main.guide.dismiss_guide') as remember, patch('main.webbrowser.open', return_value=True) as browser:
        app = LauncherApp(b, {'apps': [], 'categories': []}, config.sources())
        app.geometry('700x400'); app.update()
        assert app.guide_prompt and app.guide_prompt.winfo_ismapped()
        sidebar_buttons = [w for w in widgets(app.sidebar) if w.winfo_class() == 'Button']
        nav = next(w for w in sidebar_buttons if 'How to use' in w.cget('text'))
        nav.invoke(); app.update()
        assert app.guide_prompt is None and remember.call_count == 1
        assert app.guide_window.winfo_viewable()
        text = app.guide_text.get('1.0', 'end')
        for phrase in ['administrator permission', 'restart Windows', '+ Add app file', 'Sudo access > Set up', 'NEW Linux terminal', 'one setup', 'Copy log']:
            assert phrase.lower() in text.lower(), phrase
        buttons = [w for w in widgets(app.guide_window) if w.winfo_class() == 'Canvas' and hasattr(w, '_label')]
        next(w for w in buttons if 'GitHub:' in w.cget('text')).invoke()
        next(w for w in buttons if 'Instagram:' in w.cget('text')).invoke()
        assert [c.args[0] for c in browser.call_args_list] == [guide.GITHUB_URL, guide.INSTAGRAM_URL]
        window = app.guide_window
        app.open_guide(); assert app.guide_window is window
        window.destroy(); app.open_guide(); assert app.guide_window is not window
        close(app)
    print('PASS invitation, sidebar, guide text, support links, and reopening')


def test_dismiss_and_preference():
    b = MockBackend(); b._distro = True
    with patch('main.guide.guide_dismissed', return_value=False), patch('main.guide.dismiss_guide') as remember:
        app = LauncherApp(b, {'apps': [], 'categories': []}, config.sources())
        app.update(); app.dismiss_guide_prompt(); assert app.guide_prompt is None
        remember.assert_called_once(); close(app)
    with patch('main.guide.guide_dismissed', return_value=True):
        app = LauncherApp(b, {'apps': [], 'categories': []}, config.sources())
        assert not hasattr(app, 'guide_prompt')
        close(app)
    print('PASS dismiss and saved preference')


def test_registry():
    import types
    class Key:
        def __enter__(self): return self
        def __exit__(self, *a): pass
    values = {}
    def open_key(root, key, reserved, access):
        assert key == guide.REGISTRY_KEY
        return Key()
    def query(key, name):
        if name not in values: raise FileNotFoundError()
        return values[name], 4
    def write(key, name, reserved, kind, value): values[name] = value
    fake = types.SimpleNamespace(KEY_READ=1, KEY_SET_VALUE=2, KEY_WOW64_64KEY=4,
        HKEY_CURRENT_USER=5, REG_DWORD=4, OpenKey=open_key, QueryValueEx=query, SetValueEx=write)
    with patch.dict(sys.modules, {'winreg':fake}):
        assert not guide.guide_dismissed()
        guide.dismiss_guide()
        assert guide.guide_dismissed()
    print('PASS preference uses existing installer key only')


def test_link_failure():
    b = MockBackend(); b._distro=True
    app=LauncherApp(b, {'apps': [], 'categories': []}, config.sources(), auto_setup=False)
    with patch('main.webbrowser.open', return_value=False), patch('main.messagebox.showerror') as error:
        app._open_support_link(guide.GITHUB_URL)
        assert guide.GITHUB_URL in error.call_args.args[1]
    close(app)
    print('PASS link failure gives manual URL')

if __name__ == '__main__':
    test_prompt_and_guide(); test_dismiss_and_preference(); test_registry(); test_link_failure()
