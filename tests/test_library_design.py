"""End-user interactions for the redesigned library (mock; no WSL changes)."""
import base64,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from main import LauncherApp,BG
from core.backend import MockBackend
from core import config

def allwidgets(w):
    return [w]+[d for c in w.winfo_children() for d in allwidgets(c)]

def test_library():
    b=MockBackend();b._distro=True
    app=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
    app.geometry('760x480')
    # A real bundled PNG exercises image decoding; this is not an app identity.
    icon=base64.b64encode((config.app_dir()/'assets/brand/penguwin.png').read_bytes()).decode()
    entries=[{'name':'App one','kind':'desktop','target':'/usr/share/applications/one.desktop','icon_data':icon},
             {'name':'App two','kind':'desktop','target':'/usr/share/applications/two.desktop'}]
    app.local_entries=entries;app._render_apps();app.update()
    assert BG=='#292524' and not app.activity_visible and app.sidebar_visible
    card=app.list_frame.winfo_children()[0]
    badge=next(w for w in card.winfo_children() if w.winfo_class()=='Canvas')
    assert badge.type(badge.find_all()[0])=='image', 'real icon must be displayed'
    second=app.list_frame.winfo_children()[1]
    fallback=next(w for w in second.winfo_children() if w.winfo_class()=='Canvas')
    assert fallback.type(fallback.find_all()[0])=='polygon', 'missing icon must fall back'
    menu_btn=next(w for w in card.winfo_children() if w.winfo_class()=='Menubutton')
    menu=app.nametowidget(menu_btn.cget('menu'))
    assert menu.entrycget(0,'label')=='Launch' and menu.entrycget(2,'label')=='Remove'
    with patch.object(app,'launch_local') as launch, patch.object(app,'request_app_removal') as remove:
        menu.invoke(0);launch.assert_called_once_with(entries[0])
        menu.invoke(2);remove.assert_called_once_with(entries[0])
        launch.reset_mock()
        label=next(w for w in card.winfo_children() if w.winfo_class()=='Label')
        for t in (1000,1100):
            label.event_generate('<ButtonPress-1>',x=3,y=3,time=t)
            label.event_generate('<ButtonRelease-1>',x=3,y=3,time=t+10)
            app.update()
        launch.assert_called_once_with(entries[0])
    app.toggle_activity();app.update();assert app.activity_visible
    app.toggle_sidebar();app.after(250,app.quit);app.mainloop();app.update();assert not app.sidebar_visible and not app.activity_visible
    assert not app.sidebar.winfo_ismapped() and app.canvas.winfo_width()>500
    app.toggle_sidebar();app.after(250,app.quit);app.mainloop();app.update();assert app.sidebar_visible and app.sidebar.winfo_ismapped()
    for task in app.tk.call('after','info'): app.after_cancel(task)
    app.destroy()
    print('PASS app icons, double-click, menu actions, sidebar and log')

if __name__=='__main__': test_library()
