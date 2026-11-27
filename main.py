#!/usr/bin/env python3
"""
PenguWin - run Linux GUI apps on Windows, the simple way.

Windows  ->  wsl.exe  ->  Debian (WSL2)  ->  your app  ->  WSLg window

The app is a friendly front end. It does NOT bundle or redistribute Linux:
it downloads Debian from Debian's own servers on the user's machine, then
installs apps from Debian's own apt repositories.

Run:      python main.py                (real WSL2 backend on Windows)
          python main.py --mock         (simulated, works anywhere)
          python main.py --mock --screenshot out.png   (headless capture)

Licence: MIT (this app). Debian is a separate work, see NOTICES.md.
"""

from __future__ import annotations

import argparse
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import config, guide
from core.backend import AppState, Backend, MockBackend, WindowsWslBackend
from core.unix_backend import LinuxBackend

import tkinter as tk
from core.setup_flow import RestartRequired
from tkinter import filedialog, messagebox, simpledialog, ttk

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

BG = "#292524"
BG_ALT = "#211e1d"
CARD = "#373230"
CARD_HOVER = "#ffffff"
FG = "#f5f5f5"
FG_DIM = "#bcb4af"
ACCENT = "#ffffff"
GREEN = "#c8c8c8"
RED = "#ffffff"
AMBER = "#d4d4d4"

FONT = ("Quicksand", 10)
FONT_SM = ("Quicksand", 9)
FONT_BOLD = ("General Sans", 11, "bold")
FONT_H1 = ("General Sans", 20, "bold")
FONT_MONO = ("Consolas", 9)


class RoundedButton(tk.Canvas):
    """Small-radius button with keyboard activation and a minimal hover state."""
    def __init__(self, parent, text, command, *, kind='normal', **kwargs):
        from tkinter import font as tkfont
        self._label = text
        self._command = command
        self._kind = kind
        self._hover = False
        font = tkfont.Font(root=parent, font=FONT_SM)
        width = max(70, font.measure(text) + 26)
        height = max(30, font.metrics('linespace') + 14)
        super().__init__(parent, width=width, height=height, bg=parent.cget('bg'),
                         bd=0, highlightthickness=0, cursor='hand2', takefocus=1, **kwargs)
        self.bind('<Configure>', self._draw)
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<ButtonRelease-1>', self._on_click)
        self.bind('<Return>', self._on_key)
        self.bind('<space>', self._on_key)
        self.bind('<FocusIn>', self._draw)
        self.bind('<FocusOut>', self._draw)

    def _draw(self, event=None):
        self.delete('all')
        w, h = self.winfo_width(), self.winfo_height()
        if w < 3 or h < 3: return
        base = {'danger':'#dfdfdf', 'ghost':'#eeeeee'}.get(self._kind, '#ffffff')
        fill = '#c9c9c9' if self._hover and self._kind == 'danger' else ('#e0e0e0' if self._hover else base)
        outline = '#b0b0b0' if self.focus_get() == self else fill
        r = 5
        points = (1+r,1, w-1-r,1, w-1,1, w-1,1+r, w-1,h-1-r,
                  w-1,h-1, w-1-r,h-1, 1+r,h-1, 1,h-1, 1,h-1-r,
                  1,1+r, 1,1)
        self.create_polygon(points, smooth=True, splinesteps=12, fill=fill, outline=outline)
        self.create_text(w/2, h/2, text=self._label, fill='#111111', font=FONT_SM)

    def _on_enter(self, event): self._hover = True; self._draw()
    def _on_leave(self, event): self._hover = False; self._draw()
    def _on_click(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height(): self.invoke()
    def _on_key(self, event): self.invoke(); return 'break'
    def invoke(self): return self._command()
    def cget(self, key):
        if key == 'text': return self._label
        return super().cget(key)
    def configure(self, cnf=None, **kwargs):
        if 'text' in kwargs:
            self._label = kwargs.pop('text')
            self._draw()
        return super().configure(cnf, **kwargs)
    config = configure


def _btn(parent, text, command, *, kind='normal', **kw):
    return RoundedButton(parent, text, command, kind=kind, **kw)

def work_area(widget):
    """Visible desktop rectangle (taskbar excluded when Windows provides it)."""
    if os.name == 'nt':
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                if rect.right > rect.left and rect.bottom > rect.top:
                    return rect.left, rect.top, rect.right, rect.bottom
        except (AttributeError, OSError, ValueError):
            pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


def fit_window(window, width, height, *, parent=None):
    left, top, right, bottom = work_area(window)
    available_w, available_h = max(1, right-left), max(1, bottom-top)
    # Leave room for a normal title bar and frame.
    width = min(width, max(1, available_w - 20))
    height = min(height, max(1, available_h - 65))
    if parent is not None:
        parent.update_idletasks()
        cx = parent.winfo_rootx() + parent.winfo_width()//2
        cy = parent.winfo_rooty() + parent.winfo_height()//2
    else:
        cx, cy = (left+right)//2, (top+bottom)//2
    x = max(left, min(cx-width//2, right-width-10))
    y = max(top, min(cy-height//2, bottom-height-45))
    window.geometry(f'{width}x{height}{x:+d}{y:+d}')
    return width, height


def fit_app_name(value, font, max_width):
    """Fit a long application title into two readable lines with an ellipsis."""
    remaining = ' '.join(str(value).split())
    if not remaining:
        return ''
    max_width = max(20, max_width)
    lines = []
    for row in range(2):
        if not remaining:
            break
        count = 0
        while count < len(remaining) and font.measure(remaining[:count+1]) <= max_width:
            count += 1
        if count >= len(remaining):
            lines.append(remaining)
            remaining = ''
            break
        count = max(1, count)
        # Break at a word boundary when one fits, otherwise break a long word.
        space = remaining.rfind(' ', 0, count+1)
        if space > 0:
            count = space
        part, remaining = remaining[:count].rstrip(), remaining[count:].lstrip()
        if row == 1:
            while part and font.measure(part + '…') > max_width:
                part = part[:-1]
            part = part.rstrip() + '…'
        lines.append(part)
    return '\n'.join(lines)


class AppTile(tk.Canvas):
    """A softly rounded, focusable card for a single application."""
    def __init__(self, parent, **kw):
        super().__init__(parent, bg=BG, bd=0, highlightthickness=0, height=84,
                         width=215, takefocus=1, cursor='hand2', **kw)
        self._hover = False
        self.bind('<Configure>', self._draw, add='+')
        self.bind('<Enter>', self._enter, add='+')
        self.bind('<Leave>', self._leave, add='+')
        self.bind('<FocusIn>', self._draw, add='+')
        self.bind('<FocusOut>', self._draw, add='+')
    def _enter(self, event):
        self._hover=True
        self._draw()
    def _leave(self, event):
        self._hover=False
        self._draw()
    def _draw(self, event=None):
        self.delete('tile-bg')
        w,h=self.winfo_width(),self.winfo_height()
        if w<4 or h<4: return
        r=10
        pts=(1+r,1,w-1-r,1,w-1,1,w-1,1+r,w-1,h-1-r,
             w-1,h-1,w-1-r,h-1,1+r,h-1,1,h-1,1,h-1-r,1,1+r,1,1)
        self.create_polygon(pts,smooth=True,splinesteps=16,fill='#403936' if self._hover else CARD,
                            outline='#91827a' if self.focus_get()==self else '#514843', tags='tile-bg')
        self.tag_lower('tile-bg')
        for child in self.winfo_children():
            # Child backgrounds match the card even while hovering.
            try: child.configure(bg='#403936' if self._hover else CARD)
            except tk.TclError: pass


class LauncherApp(tk.Tk):
    def __init__(self, backend: Backend, catalog: dict, sources: dict, *, resume_setup=False, auto_setup=True):
        super().__init__()
        self.backend = backend
        self.catalog = catalog
        self.sources = sources
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self.states: dict[str, AppState] = {}
        self.rows: dict[str, dict] = {}
        self._scanning_apps = False
        self._scan_again = False
        self._last_scan_error = None
        self._filter_cat = "all"
        self._search = ""

        self.title(f"{config.APP_NAME} {config.APP_VERSION}")
        try:
            self._window_icon = tk.PhotoImage(file=str(config.app_dir() / 'assets' / 'brand' / 'penguwin.png'))
            self.iconphoto(True, self._window_icon)
        except tk.TclError:
            pass
        width, height = fit_window(self, 1050, 700)
        self.minsize(min(700, width), min(400, height))
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_styles()
        self._build_header()
        self._build_footer()
        self._build_body()
        if auto_setup and not guide.guide_dismissed():
            self._show_guide_prompt()

        self.after(80, self._pump)
        self.refresh_environment()
        self.refresh_states()
        self.after(20000, self._auto_refresh_apps)
        if auto_setup and backend.name in ("wsl2", "mock"):
            pending = backend.name == "wsl2" and (config.user_data_dir() / "setup-pending.json").exists()
            if pending or not backend.distro_installed():
                self.after(650, lambda: self.on_setup_distro(resume=pending))

    # -- styles ------------------------------------------------------------
    def _build_styles(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TNotebook.Tab", background=BG_ALT, foreground=FG_DIM, padding=(16, 8), borderwidth=0, font=FONT_SM)
        st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", FG)])
        st.configure(
            "Custom.Horizontal.TProgressbar", background=ACCENT, troughcolor=BG_ALT,
            bordercolor=BG_ALT, lightcolor=ACCENT, darkcolor=ACCENT, borderwidth=0, thickness=6,
        )
        st.configure("Vertical.TScrollbar", background='#5a514c', troughcolor=BG, bordercolor=BG,
                     arrowcolor='#e4dcd6', lightcolor='#5a514c', darkcolor='#5a514c')
        st.configure("TEntry", fieldbackground=CARD, foreground=FG, borderwidth=0)
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, borderwidth=0, font=FONT_SM)
        st.configure("Treeview.Heading", background=BG_ALT, foreground=FG_DIM, borderwidth=0, font=FONT_SM)

    # -- header ------------------------------------------------------------
    def _build_header(self):
        h = tk.Frame(self, bg=BG)
        h.pack(fill="x", padx=20, pady=(16, 8))

        left = tk.Frame(h, bg=BG)
        left.pack(side="left")
        tk.Label(left, text=config.APP_NAME, bg=BG, fg=FG, font=FONT_H1).pack(anchor="w")
        tk.Label(
            left, text="Linux applications on your Windows desktop - no dual boot, no VM window.",
            bg=BG, fg=FG_DIM, font=FONT_SM,
        ).pack(anchor="w")

        right = tk.Frame(h, bg=BG)
        right.pack(side="right")
        self.env_pill = tk.Label(
            right, text="  checking…  ", bg=BG_ALT, fg=FG_DIM, font=FONT_SM, padx=8, pady=6,
        )
        self.env_pill.pack(side="right")

    # -- body --------------------------------------------------------------
    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=(4, 8))

        # Sidebar ---------------------------------------------------------
        side = tk.Frame(body, bg=BG_ALT, width=210)
        side.pack(side="left", fill="y", padx=(0, 14))
        side.pack_propagate(False)

        tk.Label(side, text="CATEGORIES", bg=BG_ALT, fg=FG_DIM, font=("Quicksand", 8), anchor="w").pack(
            fill="x", padx=14, pady=(16, 6)
        )
        self.cat_buttons = {}
        cats = [{"id": "all", "label": "All apps"}] + self.catalog["categories"]
        for c in cats:
            b = tk.Button(
                side, text=c["label"], anchor="w", bd=0, relief="flat", bg=BG_ALT, fg=FG_DIM,
                activebackground=BG_ALT, activeforeground=FG, font=FONT, padx=14, pady=7,
                cursor="hand2", highlightthickness=0,
                command=lambda cid=c["id"]: self.set_category(cid),
            )
            b.pack(fill="x")
            self.cat_buttons[c["id"]] = b

        tk.Frame(side, bg="#242a38", height=1).pack(fill="x", padx=14, pady=12)

        self.distro_card = tk.Frame(side, bg=BG_ALT)
        self.distro_card.pack(fill="x", padx=14)
        tk.Label(self.distro_card, text="LINUX RUNTIME", bg=BG_ALT, fg=FG_DIM, font=("Quicksand", 8), anchor="w").pack(fill="x")
        self.distro_label = tk.Label(
            self.distro_card, text="checking…", bg=BG_ALT, fg=FG, font=FONT_SM, anchor="w", justify="left", wraplength=170,
        )
        self.distro_label.pack(fill="x", pady=(4, 8))

        tk.Label(
            side,
            text=f"Created by {config.APP_AUTHOR}\nPowered by Debian GNU/Linux\nDownloaded from debian.org",
            bg=BG_ALT, fg="#888888", font=("Quicksand", 8), justify="left", anchor="w",
        ).pack(side="bottom", fill="x", padx=14, pady=12)

        # Main ------------------------------------------------------------
        main = tk.Frame(body, bg=BG)
        main.pack(side="left", fill="both", expand=True)

        top = tk.Frame(main, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._on_search())
        e = tk.Entry(
            top, textvariable=self.search_var, bg=CARD, fg=FG, insertbackground=FG,
            bd=0, relief="flat", font=FONT_SM,
        )
        e.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        e.insert(0, "")
        self._search_hint = tk.Label(top, text="Search apps…", bg=CARD, fg="#888888", font=FONT_SM)
        self._search_hint.place(in_=e, x=10, rely=0.5, anchor="w")

        def _hint_on(_e=None):
            self._search_hint.place(in_=e, x=10, rely=0.5, anchor="w")

        def _hint_off(_e=None):
            self._search_hint.place_forget()

        e.bind("<FocusIn>", _hint_off)
        e.bind("<FocusOut>", _hint_on)
        _btn(top, "Refresh", self.refresh_states, kind="ghost").pack(side="left")
        _btn(top, "Maintenance", self.open_maintenance, kind="ghost").pack(side="left", padx=6)
        _btn(top, "Legal & Credits", self.open_legal, kind="ghost").pack(side="left")

        # scrollable app list
        wrap = tk.Frame(main, bg=BG)
        wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas_win = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.canvas_win, width=e.width))
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

        self._render_apps()

    def _on_wheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
            pass

    # -- footer ------------------------------------------------------------
    def _build_footer(self):
        f = tk.Frame(self, bg=BG_ALT)
        f.pack(fill="x", side="bottom")

        row = tk.Frame(f, bg=BG_ALT)
        row.pack(fill="x", padx=16, pady=(8, 2))
        self.status_lbl = tk.Label(row, text="Ready.", bg=BG_ALT, fg=FG_DIM, font=FONT_SM, anchor="w")
        self.status_lbl.pack(side="left", fill="x", expand=True)
        self.progress = ttk.Progressbar(row, style="Custom.Horizontal.TProgressbar", mode="determinate", length=240)
        self.progress.pack(side="right")

        self.log = tk.Text(
            f, height=6, bg=BG_ALT, fg="#aaaaaa", insertbackground=FG, bd=0, relief="flat",
            font=FONT_MONO, wrap="word", padx=16, pady=4,
        )
        self.log.pack(fill="x", padx=0, pady=(0, 8))
        self.log.configure(state="disabled")

    # -- helpers -----------------------------------------------------------
    def log_line(self, text: str):
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_status(self, text: str):
        self.status_lbl.configure(text=text)
        if hasattr(self, 'side_status'):
            self.side_status.configure(text=text[:100])

    def set_progress(self, done: int, total: int):
        if total > 0:
            self.progress.configure(mode="determinate", maximum=100, value=min(100, done * 100 / total))
        else:
            self.progress.configure(mode="indeterminate")
            self.progress.start(12)

    def stop_progress(self):
        try:
            self.progress.stop()
        except tk.TclError:
            pass
        self.progress.configure(mode="determinate", value=0)

    def _pump(self):
        """Drain worker messages on the Tk thread."""
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "status":
                    self.set_status(payload)
                    self.log_line(payload)
                elif kind == "log":
                    self.log_line(payload)
                elif kind == "progress":
                    self.set_progress(*payload)
                elif kind == "desktop_scan":
                    self._scanning_apps = False
                    entries, error = payload
                    if error:
                        if error != self._last_scan_error:
                            self.log_line(error)
                            self._last_scan_error = error
                    else:
                        self._last_scan_error = None
                        # AppImages do not provide desktop files and are tracked separately.
                        images = [e for e in self.local_entries if e.get('kind') == 'appimage']
                        self.local_entries = entries + images
                        self._render_apps()
                    if self._scan_again:
                        self._scan_again = False
                        self.refresh_states()
                elif kind == "removal_preview":
                    entry, plan = payload
                    self.busy = False
                    self.stop_progress()
                    if self.confirm_app_removal(entry, plan):
                        self.work(lambda e=entry, p=plan: self.remove_confirmed_app(e, p))
                    else:
                        self.set_status('App removal cancelled.')
                        self.log_line('App removal cancelled. No changes were made.')
                elif kind == "launch_result":
                    name, rc, details = payload
                    if rc not in (0, None):
                        self.set_status('Could not launch ' + name)
                        self.log_line(f'Launch failed ({name}, exit {rc}): {details or "No error details returned."}')
                        if not self.activity_visible:
                            self.toggle_activity()
                        messagebox.showerror('Launch failed', f'Could not launch {name}. See the activity log for details.')
                    else:
                        self.set_status('Launch requested: ' + name)
                        if details:
                            self.log_line('Launch diagnostics for ' + name + ':\n' + details)
                elif kind == "states":
                    self.states = payload
                    self._render_apps()
                elif kind == "done":
                    self.stop_progress()
                    self.busy = False
                    self.set_status(payload or "Done.")
                    if payload:
                        self.log_line(payload)
                    self.refresh_environment()
                    self.refresh_states()
                elif kind == "uninstall_done":
                    self.busy = False
                    self.stop_progress()
                    messagebox.showinfo("PenguWin data removed", payload)
                    self.destroy()
                    return
                elif kind == "restart":
                    self.stop_progress()
                    self.busy = False
                    self.set_status("Restart Windows to continue setup.")
                    self.log_line(payload)
                    messagebox.showinfo("Restart needed", payload)
                elif kind == "error":
                    if not self.activity_visible:
                        self.toggle_activity()
                    self.stop_progress()
                    self.busy = False
                    self.log_line("ERROR: " + payload)
                    self.set_status("Failed - see log below.")
                    messagebox.showerror("Something went wrong", "The task failed. The complete error is in the activity log below; use Copy log to share it.")
                    self.refresh_states()
        except queue.Empty:
            pass
        self.after(80, self._pump)

    def work(self, fn, *args, **kwargs):
        """Run a backend call off the UI thread."""
        if self.busy:
            messagebox.showinfo("Please wait", "Another task is still running.")
            return
        self.busy = True
        self.q.put(("status", "Working…"))

        def runner():
            try:
                fn(*args, **kwargs)
                self.q.put(("done", ""))
            except RestartRequired as e:
                self.q.put(("restart", str(e)))
            except Exception as e:  # noqa: BLE001
                self.q.put(("error", f"{e}\n\n{traceback.format_exc(limit=3)}"))

        threading.Thread(target=runner, daemon=True).start()

    # -- environment -------------------------------------------------------
    def refresh_environment(self):
        ok, msg = self.backend.check_environment()
        if self.backend.name == "mock":
            self.env_pill.configure(text="Demo mode", bg=BG_ALT, fg=FG_DIM)
            self.log_line(msg)
        elif ok:
            self.env_pill.configure(text="WSL2 ready", bg=BG_ALT, fg=GREEN)
        else:
            self.env_pill.configure(text="Setup needed", bg=BG_ALT, fg=AMBER)
            self.log_line(msg)
        self._refresh_distro_card(ok)

    def _refresh_distro_card(self, env_ok: bool | None = None):
        installed = self.backend.distro_installed()
        if installed:
            self.distro_label.configure(text="Debian GNU/Linux  |  Ready", fg=GREEN)
        else:
            self.distro_label.configure(text="Not ready yet. Debian is prepared automatically after consent.", fg=FG_DIM)

    def on_setup_distro(self, *, resume=False, app=None):
        if self.busy:
            messagebox.showinfo("Please wait", "Setup is already running.")
            return
        simulated = self.backend.name == "mock"
        title = "First-run setup" if not simulated else "First-run setup (demo)"
        description = (
            "PenguWin will download Debian GNU/Linux (about 90 MB) directly from Debian.\n\n"
            "If Windows needs WSL, Windows will ask for administrator permission. "
            "A restart may be required. Setup will resume after you sign in.\n\n"
            "Debian is provided by the Debian Project. Continue?"
        )
        if simulated:
            description = "This demo simulates first-run setup. Nothing will be downloaded or installed.\n\nContinue?"
        if not resume and not messagebox.askyesno(title, description):
            self.set_status("Setup cancelled. Choose Add app file to retry.")
            return
        def setup():
            self.backend.install_distro(
                progress=lambda d, t: self.q.put(("progress", (d, t))),
                status=lambda s: self.q.put(("status", s)),
            )
            if app:
                self.backend.install_app(app, status=lambda s: self.q.put(("status", s)))
        self.work(setup)

    def on_close(self):
        if self.busy:
            messagebox.showinfo("Please wait", "A task is running. Wait for it to finish before closing PenguWin.")
            return
        self.destroy()

    def on_remove_distro(self):
        if self.busy:
            messagebox.showinfo("Please wait", "Wait for the current task to finish.")
            return
        if self.backend.name not in ("wsl2", "mock"):
            messagebox.showerror("Unavailable", "Automatic removal is for the Windows app only.")
            return
        if not messagebox.askyesno(
            "Remove PenguWin Linux data?",
            "This permanently deletes PenguWin's Debian installation, all Linux apps and all files inside it. "
            "Back up anything you want to keep first.\n\n"
            "It also removes PenguWin's own downloads and setup data. Shared WSL components and other distributions are left alone. "
            "To uninstall the Windows app, use Windows Settings > Installed apps.\n\nContinue?",
        ):
            return
        answer = simpledialog.askstring("Confirm deletion", 'Type DELETE to permanently remove PenguWin data:', parent=self)
        if answer != "DELETE":
            return
        self.busy = True
        self.set_status("Removing PenguWin data...")
        def run_uninstall():
            try:
                self.backend.remove_distro(status=lambda s: self.q.put(("status", s)))
                self.q.put(("uninstall_done", "PenguWin Linux data was removed. To remove the Windows app, use Settings > Installed apps > PenguWin. Shared Windows WSL components were left in place."))
            except Exception as e:
                self.q.put(("error", str(e)))
        threading.Thread(target=run_uninstall, daemon=True).start()

    # -- app list ----------------------------------------------------------
    def set_category(self, cid: str):
        self._filter_cat = cid
        for k, b in self.cat_buttons.items():
            b.configure(fg=FG if k == cid else FG_DIM, bg=CARD if k == cid else BG_ALT)
        self._render_apps()

    def _on_search(self):
        self._search = self.search_var.get().strip().lower()
        self._render_apps()

    def _visible_apps(self):
        out = []
        for a in self.catalog["apps"]:
            if self._filter_cat != "all" and a["category"] != self._filter_cat:
                continue
            if self._search and self._search not in (a["name"] + " " + a["summary"]).lower():
                continue
            out.append(a)
        return out

    def _render_apps(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.rows.clear()

        if not self.backend.distro_installed():
            notice = tk.Frame(self.list_frame, bg="#202020")
            notice.pack(fill="x", pady=(0, 10))
            tk.Label(
                notice,
                text="First-run setup prepares Debian automatically. Select Install to retry if setup was stopped.",
                bg="#202020", fg=AMBER, font=FONT_SM, anchor="w", padx=14, pady=10,
            ).pack(fill="x")

        for app in self._visible_apps():
            self._render_row(app)

    def _render_row(self, app: dict):
        st = self.states.get(app["id"], AppState(app["id"]))
        card = tk.Frame(self.list_frame, bg=CARD)
        card.pack(fill="x", pady=4)

        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="x", padx=16, pady=12)

        text = tk.Frame(inner, bg=CARD)
        text.pack(side="left", fill="x", expand=True)

        title = tk.Frame(text, bg=CARD)
        title.pack(anchor="w")
        tk.Label(title, text=app["name"], bg=CARD, fg=FG, font=FONT_BOLD).pack(side="left")
        if st.installed:
            tk.Label(title, text="  installed  ", bg="#282828", fg=GREEN, font=("Quicksand", 8)).pack(side="left", padx=6)
        if st.running:
            tk.Label(title, text="  running  ", bg="#282828", fg=ACCENT, font=("Quicksand", 8)).pack(side="left")

        tk.Label(text, text=app["summary"], bg=CARD, fg=FG_DIM, font=FONT_SM, anchor="w").pack(anchor="w", pady=(2, 0))
        tk.Label(
            text, text=f"{app.get('license', '')}   ·   {app.get('homepage', '')}",
            bg=CARD, fg="#888888", font=("Quicksand", 8), anchor="w",
        ).pack(anchor="w")

        btns = tk.Frame(inner, bg=CARD)
        btns.pack(side="right")

        if not st.installed:
            _btn(btns, "Install", lambda a=app: self.on_install(a), kind="primary").pack(side="left")
        else:
            _btn(btns, "Launch", lambda a=app: self.on_launch(a), kind="primary").pack(side="left")
            _btn(btns, "Remove", lambda a=app: self.on_remove(a), kind="danger").pack(side="left")

        self.rows[app["id"]] = {"card": card, "title": title, "btns": btns}

    def refresh_states(self):
        if not self.backend.distro_installed():
            self.states = {}
            self._refresh_distro_card()
            self._render_apps()
            return

        def load():
            states = {}
            for a in self.catalog["apps"]:
                try:
                    states[a["id"]] = self.backend.app_state(a)
                except Exception:  # noqa: BLE001
                    states[a["id"]] = AppState(a["id"])
            self.q.put(("states", states))

        threading.Thread(target=load, daemon=True).start()

    # -- actions -----------------------------------------------------------
    def on_install(self, app: dict):
        if self.busy:
            messagebox.showinfo("Please wait", "Another task is still running.")
            return
        if not self.backend.distro_installed():
            self.on_setup_distro(app=app)
            return
        self.log_line(f"Installing {app['name']} from Debian's apt repository…")
        self.work(
            lambda: self.backend.install_app(
                app, status=lambda s: self.q.put(("status", s))
            )
        )

    def on_remove(self, app: dict):
        if not messagebox.askyesno("Remove app", f"Remove {app['name']} from Debian?"):
            return
        self.work(lambda: self.backend.remove_app(app, status=lambda s: self.q.put(("status", s))))

    def on_launch(self, app: dict):
        try:
            self.backend.launch_app(app)
            self.log_line(f"Launched {app['name']} - the window appears on your desktop shortly.")
            self.set_status(f"{app['name']} launching…")
            self.after(2500, self.refresh_states)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Launch failed", str(e))

    def on_shortcut(self, app: dict):
        out = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
        if not out.exists():
            out = Path.home()
        try:
            p = self.backend.create_shortcut(app, out_dir=out)
            self.log_line(f"Shortcut written: {p}")
            messagebox.showinfo(
                "Shortcut created",
                f"{p}\n\nDouble-click it to start {app['name']} without opening the launcher.",
            )
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Could not create shortcut", str(e))

    # -- extra windows -----------------------------------------------------
    def _show_guide_prompt(self):
        """Non-blocking, dismissible invitation; setup consent stays independent."""
        self.guide_prompt = tk.Frame(self.shell, bg=CARD)
        self.guide_prompt.pack(fill='x', pady=(0, 10), before=self.top_region)
        _btn(self.guide_prompt, 'Not now', self.dismiss_guide_prompt, kind='ghost').pack(side='right', padx=(0, 10), pady=8)
        _btn(self.guide_prompt, 'How to use', self.open_guide).pack(side='right', padx=6, pady=8)
        tk.Label(self.guide_prompt, text='New here? Check how to use PenguWin.', bg=CARD, fg=FG,
                 font=FONT_SM, anchor='w', justify='left', wraplength=270).pack(side='left', fill='x', expand=True, padx=12, pady=8)

    def dismiss_guide_prompt(self):
        guide.dismiss_guide()
        prompt = getattr(self, 'guide_prompt', None)
        if prompt is not None and prompt.winfo_exists():
            prompt.destroy()
        self.guide_prompt = None

    def _open_support_link(self, url):
        try:
            if not webbrowser.open(url):
                raise RuntimeError('No web browser accepted the link.')
        except Exception as exc:
            messagebox.showerror('Could not open link', f'{exc}\n\nYou can open this address manually:\n{url}', parent=self)

    def open_guide(self):
        self.dismiss_guide_prompt()
        existing = getattr(self, 'guide_window', None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return
        w = tk.Toplevel(self)
        self.guide_window = w
        w.title('How to use PenguWin')
        w.configure(bg=BG)
        w.transient(self)
        fit_window(w, 720, 620, parent=self)
        head = tk.Frame(w, bg=BG)
        head.pack(fill='x', padx=20, pady=(14, 8))
        tk.Label(head, text='How to use', bg=BG, fg=FG, font=FONT_H1, anchor='w').pack(side='left')
        _btn(head, 'Close', w.destroy).pack(side='right')
        links = tk.Frame(w, bg=BG)
        links.pack(side='bottom', fill='x', padx=20, pady=(4, 14))
        github = _btn(links, 'GitHub: @shohail-mahmud', lambda: self._open_support_link(guide.GITHUB_URL))
        instagram = _btn(links, 'Instagram: shohailmahmud09', lambda: self._open_support_link(guide.INSTAGRAM_URL))
        layout = {'stacked': None}
        def layout_links(event):
            stacked = event.width < github.winfo_reqwidth() + instagram.winfo_reqwidth() + 8
            if stacked == layout['stacked']:
                return
            layout['stacked'] = stacked
            github.pack_forget(); instagram.pack_forget()
            if stacked:
                github.pack(anchor='w', pady=(0, 4))
                instagram.pack(anchor='w')
            else:
                github.pack(side='left', padx=(0, 8))
                instagram.pack(side='left')
        links.bind('<Configure>', layout_links)
        body = tk.Frame(w, bg=BG)
        body.pack(fill='both', expand=True, padx=20, pady=(0, 6))
        scroll = ttk.Scrollbar(body, orient='vertical')
        scroll.pack(side='right', fill='y')
        text = tk.Text(body, bg=CARD, fg=FG, bd=0, relief='flat', wrap='word',
                       font=FONT, padx=18, pady=16, spacing1=2, spacing3=3,
                       yscrollcommand=scroll.set, cursor='arrow')
        self.guide_text = text
        text.pack(fill='both', expand=True)
        scroll.configure(command=text.yview)
        text.tag_configure('heading', font=FONT_BOLD, foreground=FG, spacing1=11, spacing3=4)
        text.tag_configure('body', foreground=FG_DIM)
        for heading, content in guide.SECTIONS:
            text.insert('end', heading + '\n', 'heading')
            text.insert('end', content + '\n\n', 'body')
        text.configure(state='disabled')

    def open_maintenance(self):
        w = tk.Toplevel(self)
        w.title('Maintenance')
        w.configure(bg=BG)
        w.transient(self)
        fit_window(w, 620, 445, parent=self)
        tk.Label(w, text='Maintenance', bg=BG, fg=FG, font=FONT_H1).pack(anchor='w', padx=22, pady=(12,4))
        tk.Label(w, text='Manage your PenguWin Linux environment.', bg=BG, fg=FG_DIM, font=FONT_SM).pack(anchor='w', padx=22)
        area = tk.Frame(w, bg=BG)
        area.pack(fill='both', expand=True, padx=22, pady=(9,10))
        canvas = tk.Canvas(area, bg=BG, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(area, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side='left', fill='both', expand=True)
        content = tk.Frame(canvas, bg=BG)
        content_id = canvas.create_window((0,0), window=content, anchor='nw')
        def update_scroll(event=None):
            height = max(1, canvas.winfo_height())
            canvas.configure(scrollregion=(0,0,max(1,canvas.winfo_width()),max(height,content.winfo_reqheight())))
            if content.winfo_reqheight() > height + 1:
                if not bar.winfo_manager(): bar.pack(side='right', fill='y')
            else:
                if bar.winfo_manager(): bar.pack_forget()
                canvas.yview_moveto(0)
        def resized(event):
            canvas.itemconfigure(content_id, width=event.width)
            update_scroll()
        canvas.bind('<Configure>', resized)
        content.bind('<Configure>', update_scroll)
        def wheel(event):
            if getattr(event,'num',None)==4: amount=-3
            elif getattr(event,'num',None)==5: amount=3
            else: amount=-3 if event.delta>0 else 3
            canvas.yview_scroll(amount,'units')
            return 'break'
        def item(title, description, action, button, *, danger=False):
            row = tk.Frame(content, bg=CARD)
            row.pack(fill='x', pady=(0,6))
            _btn(row, button, action, kind='danger' if danger else 'normal').pack(side='right', padx=12, pady=8)
            text = tk.Frame(row, bg=CARD)
            text.pack(side='left', fill='x', expand=True, padx=14, pady=7)
            tk.Label(text, text=title, bg=CARD, fg=FG, font=FONT_BOLD, anchor='w').pack(fill='x')
            tk.Label(text, text=description, bg=CARD, fg=FG_DIM, font=FONT_SM, anchor='w', justify='left', wraplength=300).pack(fill='x', pady=(2,0))
            for widget in (row, text, *text.winfo_children()):
                widget.bind('<MouseWheel>', wheel)
                widget.bind('<Button-4>', wheel)
                widget.bind('<Button-5>', wheel)
        item('Linux terminal', 'Open a terminal in PenguWin Debian.', self.open_linux_terminal, 'Open')
        item('Sudo access', 'Set a Linux password and enable sudo.', self.on_enable_sudo, 'Set up')
        item('Linux data', 'Permanently remove PenguWin Debian and its files.', self.on_remove_distro, 'Remove', danger=True)

    def open_linux_terminal(self):
        try:
            if not self.backend.distro_installed():
                raise RuntimeError('The PenguWin Debian instance is not ready.')
            if self.backend.name == 'mock':
                self.log_line('Linux terminal simulated. In Windows, use Maintenance > Sudo access > Set up first.')
                return
            if self.backend.name != 'wsl2':
                raise RuntimeError('The Linux terminal is available in the Windows version only.')
            self.backend._require_owned()
            from core import platform_win as pw
            subprocess.Popen([pw.wsl_exe(), '-d', self.backend.distro, '-u', 'penguwin'], creationflags=0x10)
            self.set_status('Linux terminal opened.')
            self.log_line('Terminal opened in PenguWin Debian. To use sudo, first choose Maintenance > Sudo access > Set up.')
        except Exception as e:
            messagebox.showerror('Could not open Linux terminal', str(e))

    def open_legal(self):
        w = tk.Toplevel(self)
        w.title("Legal & Credits")
        w.configure(bg=BG)
        w.transient(self)
        fit_window(w, 680, 540, parent=self)
        body = tk.Frame(w, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=14)
        scroll = ttk.Scrollbar(body, orient="vertical")
        scroll.pack(side="right", fill="y")
        txt = tk.Text(body, bg=CARD, fg=FG, bd=0, relief="flat", font=("Quicksand", 9), wrap="word", padx=18, pady=16, yscrollcommand=scroll.set)
        txt.pack(fill="both", expand=True)
        scroll.configure(command=txt.yview)
        txt.insert("end", self._legal_text())
        txt.configure(state="disabled")

    def _legal_text(self) -> str:
        up = self.sources.get("upstream", "Debian GNU/Linux")
        apps = "\n".join(f"  • {a['name']} - {a.get('license','')} - {a.get('homepage','')}" for a in self.catalog["apps"])
        return f"""LEGAL & CREDITS

{config.APP_NAME} {config.APP_VERSION}
Author: {config.APP_AUTHOR}
Copyright (c) 2026 {config.APP_AUTHOR}
MIT-licensed open source.

It is a *front end*: it calls wsl.exe (Microsoft), which runs a Linux distribution
on your own machine.

------------------------------------------------------------------
LINUX RUNTIME
------------------------------------------------------------------
Upstream: {up}
Source code: {self.sources.get('source_code_url','')}
Licences:    {self.sources.get('license_url','')}

This app does NOT bundle, mirror, or redistribute the distribution. During first-run setup, your computer downloads the image directly from Debian's own servers
({self.sources['sources'][0]['url']}). You choose app files from your own sources;
any dependencies may be downloaded from Debian's apt repositories. Debian's copyright files and licence texts stay intact inside the
installed system (/usr/share/doc, /usr/share/common-licenses).

Trademarks: Debian is a registered trademark of Software in the Public Interest, Inc.
This project is not affiliated with, endorsed by, or sponsored by the Debian Project
or Microsoft. "Windows" and "WSL" are trademarks of Microsoft Corporation.

------------------------------------------------------------------
WINDOWS SUBSYSTEM FOR LINUX
------------------------------------------------------------------
WSL2 and WSLg are Microsoft components shipped with Windows. This app only invokes
the documented `wsl.exe` command line; it does not modify or redistribute them.

------------------------------------------------------------------
FONTS
------------------------------------------------------------------
Quicksand is bundled under the SIL Open Font License 1.1.
General Sans by Indian Type Foundry is not bundled. Install it directly
from Fontshare if you want the headline font: https://www.fontshare.com/fonts/general-sans
It is subject to the ITF Free Font License, not the launcher MIT license.

------------------------------------------------------------------
APPLICATION FILES
------------------------------------------------------------------
User-selected .deb and AppImage files are not verified by PenguWin.

------------------------------------------------------------------
WHAT THIS APP DELIBERATELY DOES NOT DO
------------------------------------------------------------------
• No proprietary installers are shipped or auto-downloaded (no Discord/Zoom-style
  redistribution questions).
• No `curl | bash` install scripts from random websites.
• No third-party apt repositories or licence-key bypasses.
• No removal of distro branding or copyright notices.

------------------------------------------------------------------
DISCLAIMER
------------------------------------------------------------------
This software is provided "as is", without warranty of any kind. You are responsible
for complying with the licence of each application you install. This text is not
legal advice; review the licences of the projects you depend on before publishing.
"""

    # App library workspace. Navigation and supporting tools live in the sidebar.
    def _build_header(self):
        bar = tk.Frame(self, bg='#211e1d', height=56)
        bar.pack(fill='x')
        bar.pack_propagate(False)
        self.sidebar_toggle = tk.Button(bar, text='☰', command=self.toggle_sidebar, bg='#211e1d', fg='#ede9e6',
                                       activebackground='#393431', activeforeground='#ffffff', bd=0,
                                       font=('Segoe UI', 15), cursor='hand2', width=3, takefocus=1, highlightthickness=0)
        self.sidebar_toggle.pack(side='left', padx=(8, 3), fill='y')
        try:
            self._brand_img = tk.PhotoImage(file=str(config.app_dir() / 'assets' / 'brand' / 'penguwin.png')).subsample(8, 8)
            tk.Label(bar, image=self._brand_img, bg='#211e1d').pack(side='left', padx=(4, 9))
        except tk.TclError:
            pass
        tk.Label(bar, text='PenguWin', bg='#211e1d', fg=FG, font=('General Sans', 13, 'bold')).pack(side='left')
        tk.Frame(self, bg='#3f3936', height=1).pack(fill='x')

    def _build_footer(self):
        self.workspace = tk.Frame(self, bg=BG)
        self.workspace.pack(fill='both', expand=True)
        self.sidebar = tk.Frame(self.workspace, bg='#211e1d', width=205)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)
        self.sidebar_visible = True
        self._sidebar_animation = None
        side = self.sidebar
        tk.Label(side, text='WORKSPACE', bg='#211e1d', fg='#9e948f', font=('Quicksand', 8, 'bold'), anchor='w').pack(fill='x', padx=20, pady=(10, 4))
        def nav(text, command, active=False):
            button = tk.Button(side, text=text, command=command, anchor='w', bg='#403936' if active else '#211e1d',
                fg='#f7f3ef' if active else '#c8bfba', activebackground='#48403c', activeforeground='#ffffff',
                bd=0, relief='flat', padx=13, pady=2, font=FONT_SM, cursor='hand2', highlightthickness=0, takefocus=1)
            button.pack(fill='x', padx=10, pady=1)
            return button
        nav('  Your apps', self.show_apps, True)
        nav('  + Add app file', self.on_add_file)
        nav('  Linux terminal', self.open_linux_terminal)
        nav('  Refresh apps', self.refresh_states)
        tk.Label(side, text='MANAGE', bg='#211e1d', fg='#9e948f', font=('Quicksand', 8, 'bold'), anchor='w').pack(fill='x', padx=20, pady=(9, 4))
        nav('  Log', self.toggle_activity)
        nav('  Maintenance', self.open_maintenance)
        nav('  How to use', self.open_guide)
        nav('  Credits', self.open_legal)
        footer = tk.Frame(side, bg='#211e1d')
        footer.pack(side='bottom', fill='x', padx=20, pady=(4, 16))
        self.env_pill = tk.Label(footer, text='Checking...', bg='#211e1d', fg=FG_DIM, font=('Quicksand', 8), anchor='w')
        self.env_pill.pack(fill='x')
        self.distro_label = tk.Label(footer, text='', bg='#211e1d', fg='#9e948f', font=('Quicksand', 8), anchor='w', justify='left', wraplength=160)
        self.distro_label.pack(fill='x', pady=(3, 0))
        self.side_status = tk.Label(footer, text='Ready.', bg='#211e1d', fg='#c1b6af', font=('Quicksand', 8), anchor='w', justify='left', wraplength=160)
        self.side_status.pack(fill='x', pady=(5, 0))
        self.shell = tk.Frame(self.workspace, bg=BG)
        self.shell.pack(side='left', fill='both', expand=True, padx=28, pady=(22, 18))
        self.top_region = tk.Frame(self.shell, bg=BG)
        self.top_region.pack(fill='x')
        self.split = tk.PanedWindow(self.shell, orient='vertical', bg='#665c57', bd=0,
                                    sashwidth=7, sashrelief='flat', showhandle=True,
                                    handlepad=12, handlesize=6)
        self.split.pack(fill='both', expand=True)
        self.apps_pane = tk.Frame(self.split, bg=BG)
        self.activity_pane = tk.Frame(self.split, bg=BG_ALT)
        self.split.add(self.apps_pane, minsize=90, height=300, stretch='always')
        self.activity_visible = False
        self._split_ratio = 0.62
        self.split.bind('<Configure>', self._protect_activity_space, add='+')
        self.split.bind('<ButtonRelease-1>', self._remember_split, add='+')
        row = tk.Frame(self.activity_pane, bg=BG_ALT)
        row.pack(fill='x', padx=12, pady=(5, 2))
        tk.Label(row, text='ACTIVITY LOG', bg=BG_ALT, fg=FG, font=FONT_BOLD).pack(side='left')
        _btn(row, 'Close', self.toggle_activity).pack(side='right')
        _btn(row, 'Copy log', self.copy_log).pack(side='right', padx=(0, 7))
        self.status_lbl = tk.Label(row, text='Ready.', bg=BG_ALT, fg=FG_DIM, font=FONT_SM, anchor='w')
        self.status_lbl.pack(side='left', padx=18, fill='x', expand=True)
        self.progress = ttk.Progressbar(self.activity_pane, style='Custom.Horizontal.TProgressbar', mode='determinate')
        self.progress.pack(fill='x', padx=12, pady=(0, 3))
        logframe = tk.Frame(self.activity_pane, bg=CARD)
        logframe.pack(fill='both', expand=True, padx=12, pady=(0, 8))
        scrollbar = ttk.Scrollbar(logframe, orient='vertical')
        scrollbar.pack(side='right', fill='y')
        self.log = tk.Text(logframe, height=4, bg=CARD, fg='#eeeeee', insertbackground=FG, bd=0,
                           font=('Consolas', 10), wrap='word', padx=12, pady=6, yscrollcommand=scrollbar.set)
        self.log.pack(fill='both', expand=True)
        scrollbar.configure(command=self.log.yview)
        self.log.configure(state='disabled')

    def show_apps(self):
        if self.activity_visible:
            self.toggle_activity()

    def toggle_sidebar(self):
        if self._sidebar_animation:
            self.after_cancel(self._sidebar_animation)
            self._sidebar_animation = None
        self.sidebar_visible = not self.sidebar_visible
        if not self.sidebar_visible and self.activity_visible:
            self.toggle_activity()
        if self.sidebar_visible and not self.sidebar.winfo_manager():
            self.sidebar.configure(width=1)
            self.sidebar.pack(side='left', fill='y', before=self.shell)
        start_width = int(self.sidebar.cget('width'))
        end_width = 205 if self.sidebar_visible else 0
        start_time = time.monotonic()
        def frame():
            elapsed = min(1.0, (time.monotonic()-start_time)/0.18)
            eased = 1 - (1-elapsed)**3
            width = round(start_width + (end_width-start_width)*eased)
            self.sidebar.configure(width=max(1, width))
            if elapsed < 1:
                self._sidebar_animation = self.after(16, frame)
            else:
                self._sidebar_animation = None
                if not self.sidebar_visible:
                    self.sidebar.pack_forget()
                    self.sidebar.configure(width=205)
        frame()

    def _build_body(self):
        title = tk.Frame(self.top_region, bg=BG)
        title.pack(fill='x', pady=(2, 17))
        tk.Label(title, text='Your apps', font=('General Sans', 24, 'bold'), fg=FG, bg=BG, anchor='w').pack(side='left')
        self.app_count_label = tk.Label(title, text='0 apps', bg=BG, fg='#b3a9a3', font=FONT_SM)
        self.app_count_label.pack(side='right', anchor='s', pady=(0, 5))
        self.canvas = tk.Canvas(self.apps_pane, bg=BG, highlightthickness=0, bd=0)
        self.app_scrollbar = ttk.Scrollbar(self.apps_pane, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.app_scrollbar.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self.canvas_win = self.canvas.create_window((0, 0), window=self.list_frame, anchor='nw')
        self.list_frame.bind('<Configure>', lambda e: self._update_library_scroll())
        self.canvas.bind('<Configure>', self._resize_library)
        self._bind_app_scroll(self.canvas)
        self._bind_app_scroll(self.list_frame)
        self.local_entries = []
        self._library_columns = 0
        self._library_resize_job = None
        self._icon_images = {}
        from tkinter import font as tkfont
        self._app_name_font = tkfont.Font(root=self, font=FONT_BOLD)
        self._update_library_scroll()

    def _resize_library(self, event):
        self.canvas.itemconfigure(self.canvas_win, width=event.width)
        self._update_library_scroll()
        columns = max(1, min(4, event.width // 235))
        if columns != self._library_columns:
            self._library_columns = columns
            if self._library_resize_job:
                self.after_cancel(self._library_resize_job)
            self._library_resize_job = self.after_idle(self._resize_library_render)

    def _update_library_scroll(self):
        if not hasattr(self, 'list_frame'):
            return
        content = self.list_frame.winfo_reqheight()
        height = max(1, self.canvas.winfo_height())
        width = max(1, self.canvas.winfo_width())
        self.canvas.configure(scrollregion=(0, 0, width, max(height, content)))
        needed = content > height + 1
        if needed and not self.app_scrollbar.winfo_manager():
            self.app_scrollbar.pack(side='right', fill='y', before=self.canvas)
        elif not needed:
            if self.app_scrollbar.winfo_manager():
                self.app_scrollbar.pack_forget()
            self.canvas.yview_moveto(0)

    def _resize_library_render(self):
        self._library_resize_job = None
        self._render_apps()

    def _protect_activity_space(self, event):
        # Tk applies its own pane geometry during Configure. Adjust after it.
        if self.activity_visible:
            self.after_idle(self._apply_split)

    def _apply_split(self):
        if not self.activity_visible:
            return
        try:
            height = self.split.winfo_height()
            if height >= 190:
                target = max(90, min(int(height * self._split_ratio), height - 120))
                self.split.sash_place(0, 0, target)
        except tk.TclError:
            pass

    def _remember_split(self, event):
        if self.activity_visible and self.split.winfo_height() > 0:
            try:
                self._split_ratio = self.split.sash_coord(0)[1] / self.split.winfo_height()
            except tk.TclError:
                pass

    def toggle_activity(self):
        if self.activity_visible:
            self.split.forget(self.activity_pane)
            self.activity_visible = False
        else:
            self.split.add(self.activity_pane, minsize=90, height=155, stretch='always')
            self.activity_visible = True
            self.after_idle(self._apply_split)

    def _bind_app_scroll(self, widget):
        widget.bind('<MouseWheel>', self._scroll_apps, add='+')
        widget.bind('<Button-4>', self._scroll_apps, add='+')
        widget.bind('<Button-5>', self._scroll_apps, add='+')

    def _scroll_apps(self, event):
        if getattr(event, 'num', None) == 4:
            units = -3
        elif getattr(event, 'num', None) == 5:
            units = 3
        else:
            delta = getattr(event, 'delta', 0)
            units = -max(1, abs(delta) // 120) * (1 if delta > 0 else -1) * 3 if delta else 0
        if units:
            self.canvas.yview_scroll(units, 'units')
        return 'break'

    def copy_log(self):
        self.clipboard_clear()
        self.clipboard_append(self.log.get('1.0', 'end-1c'))
        self.set_status('Log copied to clipboard.')

    def refresh_states(self):
        if self.backend.name == 'wsl2':
            from core.local_apps import load_entries
            existing = [e for e in getattr(self, 'local_entries', []) if e.get('kind') == 'desktop']
            tracked = load_entries(self.backend)
            self.local_entries = existing + [e for e in tracked if e.get('kind') == 'appimage']
            if self._scanning_apps:
                self._scan_again = True
            elif self.backend.distro_installed():
                self._scanning_apps = True
                def scan():
                    try:
                        from core.desktop_apps import discover
                        self.q.put(('desktop_scan', (discover(self.backend), None)))
                    except Exception as e:
                        self.q.put(('desktop_scan', ([], 'App scan failed: ' + str(e))))
                threading.Thread(target=scan, daemon=True).start()
        elif not hasattr(self, 'local_entries'):
            self.local_entries = []
        self._render_apps()

    def _auto_refresh_apps(self):
        if not self.busy:
            self.refresh_states()
        self.after(20000, self._auto_refresh_apps)

    def _entry_icon(self, entry):
        data = entry.get('icon_data')
        if not data:
            return None
        if data not in self._icon_images:
            try:
                image = tk.PhotoImage(data=data, format='png')
                factor = max(1, (max(image.width(), image.height()) + 47) // 48)
                if factor > 1:
                    image = image.subsample(factor, factor)
                self._icon_images[data] = image
            except tk.TclError:
                self._icon_images[data] = None
        return self._icon_images[data]

    def _render_apps(self):
        count = len(self.local_entries)
        self.app_count_label.configure(text=f"{count} app" if count == 1 else f"{count} apps")
        scroll_position = self.canvas.yview()[0]
        for child in self.list_frame.winfo_children():
            child.destroy()
        for column in range(4):
            self.list_frame.grid_columnconfigure(column, weight=1 if column < max(1, self._library_columns) else 0, uniform='apps' if column < max(1, self._library_columns) else '')
        if not self.local_entries:
            empty = tk.Frame(self.list_frame, bg=BG)
            empty.grid(row=0, column=0, columnspan=max(1,self._library_columns), sticky='ew', pady=(34,0))
            tk.Label(empty, text='No apps yet', bg=BG, fg=FG, font=FONT_BOLD).pack(anchor='w')
            tk.Label(empty, text='Add an app file or install one from the Linux terminal.', bg=BG, fg=FG_DIM,
                     font=FONT_SM, wraplength=450, justify='left').pack(anchor='w', pady=(7,0))
        cols = max(1, self._library_columns)
        for i, entry in enumerate(self.local_entries):
            card = AppTile(self.list_frame)
            card.grid(row=i//cols, column=i%cols, padx=(0,10), pady=(0,10), sticky='nsew')
            badge = tk.Canvas(card, width=48, height=48, bg=CARD, bd=0, highlightthickness=0, cursor='hand2')
            badge.place(x=14, y=18)
            image = self._entry_icon(entry)
            if image:
                badge.create_image(24,24,image=image)
            else:
                badge.create_polygon(9,3,39,3,45,3,45,9,45,39,45,45,39,45,9,45,3,45,3,39,3,9,3,3,smooth=True,fill='#514843',outline='#514843')
                badge.create_text(24,24,text=entry['name'][:1].upper(),fill='#f3eeea',font=('General Sans',16,'bold'))
            menu_button = tk.Menubutton(card, text='⋯', bg=CARD, fg='#d4cbc5', activebackground='#514843',
                                        activeforeground='#ffffff', bd=0, font=('Segoe UI', 19), cursor='hand2',
                                        highlightthickness=0, relief='flat', takefocus=1)
            menu = tk.Menu(menu_button, tearoff=False, bg='#393330', fg=FG, activebackground='#665c57',
                           activeforeground='#ffffff', bd=1, font=FONT_SM)
            menu.add_command(label='Launch', command=lambda e=entry: self.launch_local(e))
            menu.add_separator()
            menu.add_command(label='Remove', command=lambda e=entry: self.request_app_removal(e))
            menu_button.configure(menu=menu)
            menu_button.place(relx=1.0, x=-29, y=42, anchor='center')
            name = tk.Label(card, text=entry['name'], bg=CARD, fg=FG, font=FONT_BOLD, anchor='w',
                            justify='left', cursor='hand2')
            name.place(x=76, y=42, relwidth=1.0, width=-125, height=50, anchor='w')
            def fit_title(event, label=name, title=entry['name'], popup=menu):
                fitted = fit_app_name(title, self._app_name_font, event.width-130)
                label.configure(text=fitted)
                # The full title remains available in the menu when shortened.
                if fitted.endswith('…') and popup.index('end') == 2:
                    popup.add_separator()
                    popup.add_command(label=title, state='disabled')
                elif not fitted.endswith('…') and popup.index('end') == 4:
                    popup.delete(3, 4)
            card.bind('<Configure>', fit_title, add='+')
            def launch_event(event, e=entry):
                self.launch_local(e)
                return 'break'
            for widget in (card, badge, name):
                widget.bind('<Double-Button-1>', launch_event)
                widget.bind('<Return>', launch_event)
                widget.bind('<KP_Enter>', launch_event)
            self._bind_app_scroll(card)
            self._bind_app_scroll(badge)
            self._bind_app_scroll(name)
            self._bind_app_scroll(menu_button)
        self.list_frame.update_idletasks()
        self._update_library_scroll()
        if self.list_frame.winfo_reqheight() > self.canvas.winfo_height() + 1:
            self.canvas.yview_moveto(scroll_position)

    def launch_local(self, entry):
        try:
            if not self.backend.distro_installed():
                raise RuntimeError('Debian is not ready. Add an app file to retry setup.')
            if self.backend.name == 'mock':
                self.log_line('Launch simulated: ' + entry['name'])
            else:
                from core.local_apps import launch
                proc = launch(self.backend, entry)
                self.set_status('Launching ' + entry['name'] + '...')
                self.log_line('Launch requested: ' + entry['name'] + '. Some apps may not be compatible with WSLg.')
                def monitor():
                    from core.platform_win import wait_launch
                    try:
                        rc, details = wait_launch(proc)
                        self.q.put(('launch_result', (entry['name'], rc, details)))
                    except Exception as error:
                        self.q.put(('log', 'Could not check launch status: ' + str(error)))
                threading.Thread(target=monitor, daemon=True).start()
        except Exception as e:
            self.log_line('Launch failed: ' + str(e))
            messagebox.showerror('Launch failed', str(e))

    def request_app_removal(self, entry):
        if self.busy:
            messagebox.showinfo('Please wait', 'Another task is still running.')
            return
        if not self.backend.distro_installed():
            messagebox.showerror('Debian not ready', 'Debian must be ready before an app can be removed.')
            return
        self.busy = True
        self.set_status('Checking what would be removed...')
        self.log_line('Checking removal plan for ' + entry['name'] + '.')
        def preview():
            try:
                if self.backend.name == 'mock':
                    plan = {'kind':'mock', 'removals':[entry['name']], 'details':'Demo only. No files or packages will be removed.'}
                elif self.backend.name == 'wsl2':
                    from core.app_removal import preview as get_plan
                    plan = get_plan(self.backend, entry)
                else:
                    raise RuntimeError('App removal is available in the Windows version only.')
                self.q.put(('removal_preview', (entry, plan)))
            except Exception as error:
                self.q.put(('error', str(error)))
        threading.Thread(target=preview, daemon=True).start()

    def confirm_app_removal(self, entry, plan):
        dialog = tk.Toplevel(self)
        dialog.title('Review app removal')
        dialog.configure(bg=BG)
        dialog.transient(self)
        width, height = fit_window(dialog, 630, 470, parent=self)
        dialog.minsize(min(500, width), min(380, height))
        result = {'approved': False}
        tk.Label(dialog, text='Remove ' + entry['name'] + '?', font=FONT_H1, bg=BG, fg=FG, anchor='w').pack(fill='x', padx=20, pady=(18, 4))
        if plan.get('kind') == 'deb':
            summary = ('Debian plans to remove the packages listed below. Other applications may depend on them. '
                       'Close the app first. Package removal scripts run as root. Configuration and unused dependencies may remain.')
            details = 'PACKAGES TO REMOVE\n\n' + '\n'.join(plan['removals']) + '\n\nFULL DEBIAN PREVIEW\n\n' + plan.get('details', '')
        elif plan.get('kind') == 'appimage':
            summary = 'The PenguWin copy of this AppImage will be deleted. Close it first. Your original downloaded file will be kept.'
            details = plan.get('details', '')
        else:
            summary = 'This is a simulated removal.'
            details = plan.get('details', '')
        tk.Label(dialog, text=summary, bg=BG, fg=FG_DIM, font=FONT_SM, anchor='w', justify='left', wraplength=575).pack(fill='x', padx=20, pady=(0, 10))
        buttons = tk.Frame(dialog, bg=BG)
        buttons.pack(side='bottom', fill='x', padx=20, pady=(10, 18))
        def close(approved=False):
            result['approved'] = approved
            dialog.destroy()
        _btn(buttons, 'Cancel', lambda: close(False)).pack(side='right', padx=(8, 0))
        _btn(buttons, 'Remove app', lambda: close(True), kind='danger').pack(side='right')
        box = tk.Frame(dialog, bg=CARD)
        box.pack(fill='both', expand=True, padx=20)
        bar = ttk.Scrollbar(box, orient='vertical')
        bar.pack(side='right', fill='y')
        text = tk.Text(box, bg=CARD, fg=FG, bd=0, font=FONT_MONO, wrap='word', padx=12, pady=10, yscrollcommand=bar.set)
        text.pack(fill='both', expand=True)
        bar.configure(command=text.yview)
        text.insert('1.0', details)
        text.configure(state='disabled')
        dialog.protocol('WM_DELETE_WINDOW', lambda: close(False))
        dialog.grab_set()
        self.wait_window(dialog)
        return result['approved']

    def remove_confirmed_app(self, entry, plan):
        if self.backend.name == 'mock':
            self.local_entries = [e for e in self.local_entries if e is not entry]
            self.q.put(('status', 'App removal simulated.'))
        else:
            from core.app_removal import execute
            execute(self.backend, plan, status=lambda text: self.q.put(('status', text)))

    def on_enable_sudo(self):
        if self.busy:
            messagebox.showinfo('Please wait', 'Another task is still running.')
            return
        if not self.backend.distro_installed():
            messagebox.showerror('Debian not ready', 'Finish Debian setup before configuring sudo.')
            return
        if not messagebox.askyesno('Set up sudo?',
            'This installs sudo in the PenguWin-owned Debian and grants its penguwin user administrator rights inside that Debian. '
            'A console will ask you to create a Linux password. If one already exists, it will be reset. '
            'The password will not appear as you type. Only do this if you want sudo access.\n\nContinue?'):
            return
        def setup_sudo():
            if self.backend.name == 'mock':
                self.q.put(('status', 'Sudo setup simulated.'))
            elif self.backend.name == 'wsl2':
                from core.sudo_setup import enable_sudo
                enable_sudo(self.backend, status=lambda text: self.q.put(('status', text)))
            else:
                raise RuntimeError('Sudo setup is available in the Windows version only.')
        self.work(setup_sudo)

    def on_add_file(self):
        if self.busy:
            messagebox.showinfo('Please wait', 'Another task is still running.')
            return
        filename = filedialog.askopenfilename(title='Choose a Linux app', filetypes=[('Linux app files', '*.deb *.AppImage *.appimage'), ('Debian package', '*.deb'), ('AppImage', '*.AppImage *.appimage')])
        if not filename:
            return
        if Path(filename).suffix.lower() not in ('.deb', '.appimage'):
            messagebox.showerror('Unsupported file', 'Choose a .deb or .AppImage file.')
            return
        warning = ('Only install files you trust. .deb packages can run installation scripts as root inside Debian. '
                   'AppImages execute code as your Linux user. WSL can access your Windows files. '
                   'PenguWin does not verify the file or guarantee compatibility.\n\nContinue?')
        if not messagebox.askyesno('Trust this app file?', warning):
            return
        if not self.backend.distro_installed():
            self.on_setup_distro(file_path=filename)
        else:
            self.work(lambda: self._install_local(filename))

    def _install_local(self, filename):
        if self.backend.name == 'mock':
            self.local_entries.append({'name': Path(filename).stem, 'kind': 'appimage', 'target': 'mock'})
            self.q.put(('status', 'App installation simulated.'))
        elif self.backend.name == 'wsl2':
            from core.local_apps import install_file
            install_file(self.backend, filename, status=lambda s: self.q.put(('status', s)))
        else:
            raise RuntimeError('Local file installation is available in the Windows version only.')

    def on_setup_distro(self, *, resume=False, app=None, file_path=None):
        if self.busy:
            messagebox.showinfo('Please wait', 'Setup is already running.')
            return
        simulated = self.backend.name == 'mock'
        description = ('If needed, PenguWin will download Debian directly from Debian (about 90 MB). '
                       'Existing WSL is checked and reused when ready. If Windows needs changes, '
                       'it may request administrator permission and a restart.\n\n'
                       'Debian is provided by the Debian Project. Continue?')
        if simulated:
            description = 'This demo simulates first-run setup. Nothing will be downloaded or installed.\n\nContinue?'
        if not resume and not messagebox.askyesno('First-run setup', description):
            self.set_status('Setup cancelled. Add an app file to retry.')
            return
        def setup():
            self.backend.install_distro(progress=lambda d, t: self.q.put(('progress', (d, t))), status=lambda s: self.q.put(('status', s)))
            if file_path:
                self._install_local(file_path)
        self.work(setup)


    # -- screenshot helper (used for docs/demos) ---------------------------
    def screenshot(self, path: str):
        self.update_idletasks()
        self.update()
        try:
            from PIL import ImageGrab  # type: ignore

            x, y = self.winfo_rootx(), self.winfo_rooty()
            w, h = self.winfo_width(), self.winfo_height()
            ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)
            return
        except Exception:
            pass
        try:  # Linux fallback
            os.system(f"import -window root {path} 2>/dev/null")
        except Exception:
            pass


# ---------------------------------------------------------------------------


def build_backend(mock: bool, linux: bool = False) -> Backend:
    if mock:
        return MockBackend()
    if linux:
        return LinuxBackend(config.active_source(), config.plain_dir(), display=os.environ.get("DISPLAY", ":99"))
    src = config.active_source()
    return WindowsWslBackend(config.DISTRO_NAME, src, config.user_data_dir() / "downloads")


def main(argv=None):
    ap = argparse.ArgumentParser(description="PenguWin")
    ap.add_argument("--resume-setup", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--remove-owned-data", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--record-shortcut", choices=('desktop', 'start'), help=argparse.SUPPRESS)
    ap.add_argument("--check-shortcut", choices=('desktop', 'start'), help=argparse.SUPPRESS)
    ap.add_argument("--mock", action="store_true", help="simulate everything, no WSL needed")
    ap.add_argument("--linux", action="store_true", help="use a real chroot harness on Linux (testing)")
    ap.add_argument("--screenshot", metavar="PNG", help="save a screenshot and exit")
    args = ap.parse_args(argv)

    if not args.mock and not args.linux and os.name != "nt":
        print("This app targets Windows. Use --mock (UI demo) or --linux (chroot harness).", file=sys.stderr)
        return 2

    if args.record_shortcut or args.check_shortcut:
        from core.shortcut_ownership import record, matches
        try:
            if args.record_shortcut:
                record(args.record_shortcut)
                return 0
            return 0 if matches(args.check_shortcut) else 1
        except Exception:
            return 1

    if args.remove_owned_data:
        # Only invoked after the Windows uninstaller explicitly confirms data
        # deletion. Do not create an empty app-data directory during cleanup.
        backend = WindowsWslBackend(config.DISTRO_NAME, config.active_source(), config.user_data_path() / 'downloads')
        try:
            backend.remove_distro(status=lambda _message: None)
            return 0
        except Exception as error:
            messagebox.showerror('Could not remove Linux data', str(error))
            return 1

    from core.fonts import load_windows_fonts
    load_windows_fonts()
    cat, src = {'apps': [], 'categories': []}, config.sources()
    app = LauncherApp(build_backend(args.mock, args.linux), cat, src, resume_setup=args.resume_setup,
                      auto_setup=not bool(args.screenshot))

    if args.screenshot:
        app.after(1200, lambda: (app.screenshot(args.screenshot), app.destroy()))
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
