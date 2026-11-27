#!/usr/bin/env python3
"""
Browser demo host - plain HTTP only (no websockets), so it works inside
sandboxed preview iframes.

  GET  /            HTML page: live screen (MJPG) + mouse/key forwarding
  GET  /stream      multipart/x-mixed-replace MJPG stream of the X display
  POST /input       {"type":"click","x":0.5,"y":0.3,"button":1}
                    {"type":"key","key":"Return"}
                    {"type":"type","text":"gimp"}
  POST /shot        saves a PNG snapshot to docs/screenshots/live-<ts>.png

Requires (Linux): Xvfb on the display, xdotool, ffmpeg, `import` (ImageMagick).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DISPLAY = os.environ.get("DISPLAY", ":99")
SIZE = os.environ.get("SCREEN_SIZE", "1240x820")
PORT = int(os.environ.get("PORT", "8080"))
ROOT = Path(__file__).resolve().parent.parent

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>PenguWin - live demo</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; background:#000000; color:#f5f5f5; font:14px/1.5 "Quicksand",system-ui,sans-serif; }
  header { display:flex; align-items:center; gap:14px; padding:12px 18px; background:#101010; border-bottom:1px solid #303030; position:sticky; top:0; z-index:5;}
  header h1 { font-family:"General Sans",sans-serif; font-size:15px; margin:0; font-weight:600; letter-spacing:.2px;}
  .pill { font-size:11px; padding:3px 9px; border-radius:2px; background:#222222; color:#ffffff;}
  .hint { font-size:12px; color:#aaaaaa; margin-left:auto;}
  .wrap { display:flex; gap:16px; padding:16px; align-items:flex-start; flex-wrap:wrap;}
  .screen { flex:1 1 720px; min-width:320px; background:#000; border:1px solid #303030; border-radius:2px; overflow:hidden; line-height:0;}
  .screen img { width:100%; height:auto; display:block; cursor:crosshair; image-rendering:auto;}
  aside { flex:0 0 250px; display:flex; flex-direction:column; gap:10px;}
  .card { background:#161616; border:1px solid #303030; border-radius:2px; padding:12px;}
  .card h2 { margin:0 0 8px; font-size:12px; text-transform:uppercase; letter-spacing:.6px; color:#aaaaaa; font-weight:600;}
  button, input { font:inherit; }
  button { width:100%; padding:8px 10px; margin-bottom:6px; border:0; border-radius:2px; background:#ffffff; color:#000000; cursor:pointer; text-align:left;}
  button:hover { background:#454545;}
  button.primary { background:#ffffff; color:#000000; font-weight:600;}
  button.ghost { background:#ffffff; color:#000000;}
  input[type=text] { width:100%; padding:8px; border-radius:2px; border:1px solid #454545; background:#000000; color:#f5f5f5; margin-bottom:6px;}
  ol { margin:0; padding-left:18px; color:#aaaaaa; font-size:12.5px;}
  li { margin-bottom:4px;}
  code { color:#9fe8c4; font-family:Consolas,monospace; font-size:12px;}
</style></head><body>
<header>
  <h1>PenguWin - live demo</h1>
  <span class="pill">simulated backend</span>
  <span class="hint" id="status">connecting…</span>
</header>
<div class="wrap">
  <div class="screen"><img id="scr" src="/frame" alt="live screen"></div>
  <aside>
    <div class="card">
      <h2>Try it</h2>
      <ol>
        <li>Confirm first-run setup when the demo opens.</li>
        <li>Watch setup run automatically. The download is simulated.</li>
        <li>Click <b>Install</b> on an app, then <b>Launch</b>.</li>
        <li>Open <b>Legal &amp; Credits</b> for attribution.</li>
      </ol>
    </div>
    <div class="card">
      <h2>Keyboard</h2>
      <input id="txt" type="text" placeholder="type text, press Enter">
      <button onclick="send({type:'key',key:'Return'})">Return</button>
      <button onclick="send({type:'key',key:'Escape'})">Escape</button>
      <button class="ghost" onclick="window.open('/shot','_blank')">Save screenshot</button>
    </div>
    <div class="card">
      <h2>Note</h2>
      <div style="font-size:12.5px;color:#aaaaaa">Runs the real GUI here on Linux with a
      simulated WSL backend, so you can click through the flow. On a real Windows machine
      the same buttons download Debian and drive <code>wsl.exe</code>.</div>
    </div>
  </aside>
</div>
<script>
const img = document.getElementById('scr');
const statusEl = document.getElementById('status');
function send(payload){
  return fetch('/input',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
}
img.addEventListener('click', e => {
  const r = img.getBoundingClientRect();
  send({type:'click', x:(e.clientX-r.left)/r.width, y:(e.clientY-r.top)/r.height, button:1});
});
img.addEventListener('contextmenu', e => { e.preventDefault();
  const r = img.getBoundingClientRect();
  send({type:'click', x:(e.clientX-r.left)/r.width, y:(e.clientY-r.top)/r.height, button:3});
});
const txt = document.getElementById('txt');
txt.addEventListener('keydown', e => {
  if (e.key === 'Enter') { send({type:'type', text: txt.value}).then(() => send({type:'key', key:'Return'})); txt.value=''; e.preventDefault(); }
});
function nextFrame() { setTimeout(() => { img.src = '/frame?t=' + Date.now(); }, 500); }
img.onload = () => { statusEl.textContent = 'live'; nextFrame(); };
img.onerror = () => { statusEl.textContent = 'reconnecting…'; nextFrame(); };
img.addEventListener('wheel', e => { e.preventDefault(); send({type:'click', x:0.85, y:0.5, button:e.deltaY > 0 ? 5 : 4}); }, {passive:false});
</script></body></html>
"""


def xdo(*args: str) -> None:
    subprocess.run(["xdotool", *args], env={**os.environ, "DISPLAY": DISPLAY},
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_a):  # quiet
        pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith("/frame"):
            p = subprocess.run(["import", "-display", DISPLAY, "-window", "root", "jpeg:-"], capture_output=True, timeout=15)
            if p.returncode:
                self.send_error(503, "Display unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(p.stdout)))
            self.end_headers()
            self.wfile.write(p.stdout)
        elif self.path.startswith("/stream"):
            self.stream()
        elif self.path.startswith("/shot"):
            out = ROOT / "docs" / "screenshots" / f"live-{int(time.time())}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["import", "-display", DISPLAY, "-window", "root", str(out)])
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_error(404)

    def stream(self):
        w, h = SIZE.split("x")
        cmd = [
            "ffmpeg", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "1",
            "-framerate", "8", "-video_size", SIZE, "-i", f"{DISPLAY}.0",
            "-vf", "scale=1240:-2", "-q:v", "7", "-f", "mpjpeg", "-boundary_tag", "ffserver", "-",
        ]
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=ffserver")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        try:
            while True:
                chunk = p.stdout.read(4096)  # type: ignore[union-attr]
                if not chunk:
                    break
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            p.kill()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            data = {}

        if self.path.startswith("/input"):
            w, h = (int(v) for v in SIZE.split("x"))
            kind = data.get("type")
            if kind == "click":
                x = int(float(data.get("x", 0)) * w)
                y = int(float(data.get("y", 0)) * h)
                btn = int(data.get("button", 1))
                xdo("mousemove", str(x), str(y))
                xdo("click", str(btn))
            elif kind == "key":
                xdo("key", str(data.get("key", "Return")))
            elif kind == "type":
                xdo("type", "--delay", "40", str(data.get("text", "")))
            elif kind == "pmove":
                xdo("mousemove", str(int(data.get("x", 0) * w)), str(int(data.get("y", 0) * h)))

        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


def main() -> int:
    for tool in ("ffmpeg", "xdotool", "import"):
        if not shutil.which(tool):
            print(f"missing tool: {tool}", file=sys.stderr)
            return 1
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    srv.daemon_threads = True
    print(f"serving http://0.0.0.0:{PORT}  (display {DISPLAY}, {SIZE})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
