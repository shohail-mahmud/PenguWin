"""GUI removal and launch workflow using mock backend only."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from main import LauncherApp
from core.backend import MockBackend
from core import config

def find(widget,text):
    try:
        if widget.cget('text')==text: return widget
    except Exception: pass
    for c in widget.winfo_children():
        found=find(c,text)
        if found: return found
    return None

def test_remove_confirmation():
    b=MockBackend();b._distro=True
    app=LauncherApp(b,{'apps':[], 'categories':[]},config.sources(),auto_setup=False)
    entry={'name':'Example','kind':'desktop','target':'/usr/share/applications/example.desktop'}
    app.local_entries=[entry];app._render_apps();app.update()
    button=next(w for w in app.list_frame.winfo_children()[0].winfo_children() if w.winfo_class()=='Menubutton')
    menu=app.nametowidget(button.cget('menu'))
    assert menu.entrycget(0,'label')=='Launch' and menu.entrycget(2,'label')=='Remove'
    with patch.object(app,'confirm_app_removal',side_effect=[False,True]) as confirm:
        app.after(100,lambda: app.request_app_removal(entry))
        def retry():
            assert app.local_entries == [entry], 'cancel must preserve entry'
            app.request_app_removal(entry)
        app.after(500,retry)
        app.after(1200,app.quit)
        app.mainloop()
    assert confirm.call_count==2 and not app.local_entries
    assert 'removal simulated' in app.log.get('1.0','end').lower()
    for task in app.tk.call('after','info'): app.after_cancel(task)
    app.destroy()
    print('PASS launch and remove buttons, cancel and confirm')

def test_review_dialog():
    b=MockBackend();b._distro=True
    app=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
    plan={'kind':'deb','removals':['vlc','vlc-plugin'],'details':'Full apt preview text'}
    entry={'name':'VLC','kind':'desktop','target':'/usr/share/applications/vlc.desktop'}
    def cancel_dialog():
        dialog=next(w for w in app.winfo_children() if w.winfo_class()=='Toplevel')
        assert find(dialog,'Remove app') and find(dialog,'Cancel')
        widgets=[]
        def walk(w):
            widgets.append(w)
            for c in w.winfo_children(): walk(c)
        walk(dialog)
        box=next(w for w in widgets if w.winfo_class()=='Text')
        assert 'vlc-plugin' in box.get('1.0','end') and 'Full apt preview text' in box.get('1.0','end')
        find(dialog,'Cancel').invoke()
    app.after(100,cancel_dialog)
    assert app.confirm_app_removal(entry,plan) is False
    for task in app.tk.call('after','info'): app.after_cancel(task)
    app.destroy()
    print('PASS readable full removal review dialog')

if __name__=='__main__':
    test_remove_confirmation()
    test_review_dialog()
