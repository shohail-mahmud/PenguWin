"""Regression tests for scrolling, animated sidebar and fitted windows."""
import sys,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import tkinter as tk
from main import LauncherApp,fit_window
from core.backend import MockBackend
from core import config

def app_create():
    b=MockBackend();b._distro=True
    app=LauncherApp(b,{'apps':[],'categories':[]},config.sources(),auto_setup=False)
    app.geometry('760x480+0+0');app.update()
    return app

def end(app):
    for task in app.tk.call('after','info'):app.after_cancel(task)
    app.destroy()

def test_scroll_clamped():
    app=app_create()
    assert app.canvas.yview()==(0.0,1.0) and not app.app_scrollbar.winfo_manager()
    app.local_entries=[{'name':f'App{i}','kind':'desktop','target':f'/usr/share/applications/{i}.desktop'} for i in range(40)]
    app._render_apps();app.update()
    assert app.app_scrollbar.winfo_manager() and app.canvas.yview()[1]<1
    app.canvas.yview_moveto(1);app.update()
    app.local_entries=app.local_entries[:2];app._render_apps();app.update()
    assert app.canvas.yview()==(0.0,1.0) and not app.app_scrollbar.winfo_manager()
    assert abs(app.canvas.canvasy(0))<1
    app.canvas.event_generate('<MouseWheel>',delta=120);app.update()
    assert app.canvas.yview()==(0.0,1.0) and abs(app.canvas.canvasy(0))<1
    assert app.list_frame.winfo_children()[0].winfo_y()<10
    end(app);print('PASS no empty scrolling and tiles return to top')

def test_animated_reverse():
    app=app_create();app.toggle_sidebar()
    # Reverse while the transition is still active.
    assert app._sidebar_animation is not None
    app.toggle_sidebar();app.after(300,app.quit);app.mainloop();app.update()
    assert app.sidebar_visible and app.sidebar.winfo_ismapped() and int(app.sidebar.cget('width'))==205
    app.toggle_sidebar();app.after(300,app.quit);app.mainloop();app.update()
    assert not app.sidebar_visible and not app.sidebar.winfo_ismapped()
    end(app);print('PASS sidebar animation, reversal and final state')

def test_center_and_bounds():
    app=app_create()
    with patch('main.work_area',return_value=(0,0,800,500)):
        w=tk.Toplevel(app);width,height=fit_window(w,1100,800,parent=app);app.update()
        assert width==780 and height==435
        assert 0<=w.winfo_x()<=20 and 0<=w.winfo_y()<=20
        assert w.winfo_x()+width<=800 and w.winfo_y()+height+45<=500
        w.destroy()
    app.open_maintenance();app.update()
    child=next(w for w in app.winfo_children() if w.winfo_class()=='Toplevel')
    alltext=[]
    def walk(w):
        try:alltext.append(str(w.cget('text')))
        except Exception:pass
        for c in w.winfo_children():walk(c)
    walk(child)
    assert 'Maintenance' in alltext and 'Set up' in alltext and 'OS version' not in alltext
    assert child.winfo_width()<=app.winfo_screenwidth() and child.winfo_height()+45<=app.winfo_screenheight()
    child.destroy();end(app);print('PASS fitted centered windows and simplified maintenance')

def test_long_titles():
    app=app_create()
    full='A really extraordinarily supercalifragilisticexpialidocious application title'
    app.local_entries=[{'name':full,'kind':'desktop','target':'/usr/share/applications/test.desktop'}]
    app._render_apps();app.update()
    tile=app.list_frame.winfo_children()[0]
    label=next(w for w in tile.winfo_children() if w.winfo_class()=='Label')
    button=next(w for w in tile.winfo_children() if w.winfo_class()=='Menubutton')
    popup=app.nametowidget(button.cget('menu'))
    assert label.cget('text').endswith('…') and len(label.cget('text').splitlines())<=2
    assert popup.entrycget(4,'label')==full and popup.entrycget(4,'state')=='disabled'
    assert label.winfo_height() <= tile.winfo_height()
    end(app);print('PASS long app titles fit and remain available in menu')

if __name__=='__main__':test_scroll_clamped();test_animated_reverse();test_center_and_bounds();test_long_titles()
