"""Tiny localhost web server streaming a detailed match to the browser.

Started by ``MatchLiveScreen`` so the live tactical view can be watched
in a real browser, where JavaScript animates the dots at display rate
(60fps) by interpolating between the server's snapshots. Binds to
127.0.0.1 on an ephemeral port only; the sole POST actions are the
match controls (pause / speed / skip / continue).
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FIFA-69 Live Match</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, Segoe UI, Roboto, sans-serif; background: #0b1518; color: #e6f4f6; }
  #wrap { max-width: 1100px; margin: 0 auto; padding: 12px 16px 20px; }
  #scorebug { background: #123038; border: 1px solid #2dd4bf; border-radius: 10px; padding: 10px 16px; transition: box-shadow .3s; }
  #scorebug.goal-flash { box-shadow: 0 0 0 3px #facc15, 0 0 28px #facc15; }
  #sb-title { font-size: 22px; font-weight: 700; }
  #sb-minute { color: #facc15; font-weight: 700; margin-left: 10px; }
  #momentum { display: flex; height: 12px; border-radius: 6px; overflow: hidden; margin: 8px 0 2px; background: #e879f9; }
  #mom-fill { background: #22d3ee; height: 100%; transition: width .15s linear; }
  #mom-labels { display: flex; justify-content: space-between; font-size: 12px; color: #9fd8e8; }
  #sb-sub { font-size: 14px; color: #cbe9f2; margin-top: 4px; }
  #pitch-holder { margin-top: 12px; }
  svg#pitch { width: 100%; height: auto; display: block; background: #0e2a1e; border-radius: 12px; }
  .pitch-line { stroke: rgba(255,255,255,.75); stroke-width: 2; fill: none; }
  .player-num { font-size: 11px; font-weight: 700; text-anchor: middle; pointer-events: none; }
  #controls { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
  button { background: #164e63; color: #e6f4f6; border: 1px solid #2dd4bf; border-radius: 8px; padding: 8px 16px; font-size: 15px; cursor: pointer; }
  button:disabled { opacity: .35; cursor: default; }
  button.primary { background: #15803d; }
  #feed { background: #0f242c; border: 1px solid #155e63; border-radius: 10px; padding: 10px 14px; height: 190px; overflow-y: auto; font-size: 14px; line-height: 1.45; }
  #feed .goal { color: #4ade80; font-weight: 700; }
  #feed .save { color: #facc15; }
  #feed .miss { color: #f87171; }
  #feed .decision { color: #e879f9; }
  #feed .red_card { color: #ef4444; font-weight: 700; }
  #feed .yellow_card { color: #fbbf24; }
  .hint { color: #7fb6c4; font-size: 13px; margin-top: 6px; }
</style>
</head>
<body>
<div id="wrap">
  <div id="scorebug">
    <div><span id="sb-title">Live match</span><span id="sb-minute"></span></div>
    <div id="momentum"><div id="mom-fill"></div></div>
    <div id="mom-labels"><span id="mom-home"></span><span>momentum</span><span id="mom-away"></span></div>
    <div id="sb-sub"></div>
  </div>
  <div id="pitch-holder">
    <svg id="pitch" viewBox="0 0 800 520" role="img" aria-label="Live tactical pitch">
      <rect x="12" y="12" width="776" height="496" class="pitch-line"/>
      <line x1="12" y1="260" x2="788" y2="260" class="pitch-line"/>
      <circle cx="400" cy="260" r="68" class="pitch-line"/>
      <circle cx="400" cy="260" r="3" fill="rgba(255,255,255,.8)"/>
      <rect x="250" y="12" width="300" height="92" class="pitch-line"/>
      <rect x="325" y="12" width="150" height="40" class="pitch-line"/>
      <rect x="250" y="416" width="300" height="92" class="pitch-line"/>
      <rect x="325" y="468" width="150" height="40" class="pitch-line"/>
      <rect x="372" y="2" width="56" height="10" fill="#fff"/>
      <rect x="372" y="508" width="56" height="10" fill="#fff"/>
      <g id="players"></g>
      <circle id="ball" r="7" fill="#fde047" stroke="#854d0e" stroke-width="2"/>
    </svg>
  </div>
  <div id="controls">
    <button id="pauseBtn">⏸ Pause</button>
    <button id="speedBtn">Speed 1x</button>
    <button id="skipBtn">⏩ Skip to Full-Time</button>
    <button id="continueBtn" class="primary" disabled>Continue</button>
  </div>
  <div id="feed"></div>
  <div class="hint">Browser view of the desktop detailed match — dots are interpolated at display rate for smooth motion. Decisions are made in the desktop app. Home = cyan (attacking up), Away = magenta (attacking down).</div>
</div>
<script>
const playersG = document.getElementById('players');
const ballEl = document.getElementById('ball');
const feedEl = document.getElementById('feed');
let dots = [];           // {circle, label}
let prev = null, curr = null, tPrev = 0, tCurr = 0;
let renderedFeed = 0, lastScore = null, speed = 1;

function ensureDots(players) {
  while (dots.length < players.length) {
    const i = dots.length;
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    c.setAttribute('r', '12');
    c.setAttribute('stroke', 'rgba(0,0,0,.45)');
    c.setAttribute('stroke-width', '1.5');
    const t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    t.setAttribute('class', 'player-num');
    t.textContent = String(i + 1);
    g.appendChild(c); g.appendChild(t);
    playersG.appendChild(g);
    dots.push({g, c, t});
  }
}

function placeDot(d, x, y, color, numColor) {
  d.c.setAttribute('cx', x); d.c.setAttribute('cy', y);
  d.c.setAttribute('fill', color);
  d.t.setAttribute('x', x); d.t.setAttribute('y', y + 4);
  d.t.setAttribute('fill', numColor || '#06202b');
}

function render(now) {
  if (curr) {
    let a = 1;
    if (prev && tCurr > tPrev) a = Math.min(1, Math.max(0, (now - tPrev) / (tCurr - tPrev)));
    const players = curr.players;
    ensureDots(players);
    for (let i = 0; i < players.length; i++) {
      const p = players[i];
      const q = (prev && prev.players[i]) ? prev.players[i] : p;
      const x = 12 + (q.x + (p.x - q.x) * a) * 776;
      const y = 12 + (q.y + (p.y - q.y) * a) * 496;
      const home = p.side === 'home';
      placeDot(dots[i], x, y, home ? '#22d3ee' : '#e879f9');
      if (p.name) dots[i].c.setAttribute('data-name', p.name);
    }
    const b = curr.ball, qb = (prev && prev.ball) ? prev.ball : b;
    ballEl.setAttribute('cx', 12 + (qb.x + (b.x - qb.x) * a) * 776);
    ballEl.setAttribute('cy', 12 + (qb.y + (b.y - qb.y) * a) * 496);
  }
  requestAnimationFrame(render);
}
requestAnimationFrame(render);

function applyState(s) {
  document.getElementById('sb-title').textContent =
    s.home_name + ' ' + s.score[0] + '–' + s.score[1] + ' ' + s.away_name;
  document.getElementById('sb-minute').textContent = s.minute + "'";
  document.getElementById('mom-fill').style.width = (((s.momentum + 1) / 2) * 100) + '%';
  document.getElementById('mom-home').textContent = s.home_name;
  document.getElementById('mom-away').textContent = s.away_name;
  document.getElementById('sb-sub').textContent =
    'xG ' + s.xg[0].toFixed(2) + '–' + s.xg[1].toFixed(2) +
    '   •   Possession ' + s.possession[0] + '%–' + s.possession[1] + '%';
  const scoreKey = s.score.join('-');
  if (lastScore !== null && scoreKey !== lastScore) {
    const sb = document.getElementById('scorebug');
    sb.classList.add('goal-flash');
    setTimeout(() => sb.classList.remove('goal-flash'), 1400);
  }
  lastScore = scoreKey;
  if (s.feed) {
    let appended = false;
    for (const item of s.feed) {
      if (item.seq > renderedFeed) {
        const div = document.createElement('div');
        div.className = item.kind || '';
        div.textContent = item.text;
        feedEl.appendChild(div);
        renderedFeed = item.seq;
        appended = true;
      }
    }
    if (appended) {
      while (feedEl.children.length > 220) feedEl.removeChild(feedEl.firstChild);
      feedEl.scrollTop = feedEl.scrollHeight;
    }
  }
  document.getElementById('pauseBtn').textContent = s.paused ? '▶ Resume' : '⏸ Pause';
  speed = s.speed || 1;
  document.getElementById('speedBtn').textContent = 'Speed ' + speed + 'x';
  document.getElementById('continueBtn').disabled = !s.finished;
  if (s.failed) {
    const div = document.createElement('div');
    div.className = 'miss';
    div.textContent = '⚠ Match simulation failed — press Continue in the desktop app or here.';
    feedEl.appendChild(div);
    document.getElementById('continueBtn').disabled = false;
  }
}

async function poll() {
  try {
    const resp = await fetch('/state', {cache: 'no-store'});
    if (resp.ok) {
      const s = await resp.json();
      prev = curr; tPrev = tCurr;
      curr = s; tCurr = performance.now();
      applyState(s);
    }
  } catch (e) { /* server gone (match finished) — keep last frame */ }
}
setInterval(poll, 120);
poll();

async function post(action, body) {
  try {
    await fetch('/' + action, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body || {})});
  } catch (e) {}
  poll();
}
document.getElementById('pauseBtn').onclick = () => post('pause');
document.getElementById('speedBtn').onclick = () => {
  const next = speed === 1 ? 2 : speed === 2 ? 4 : 1;
  post('speed', {speed: next});
};
document.getElementById('skipBtn').onclick = () => post('skip');
document.getElementById('continueBtn').onclick = () => post('continue');
</script>
</body>
</html>
"""


class LiveWebServer:
    """Serves the browser live view for one MatchLiveScreen instance."""

    def __init__(self, snapshot_fn, control_fn) -> None:
        self._snapshot_fn = snapshot_fn
        self._control_fn = control_fn
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int | None:
        if self._server is None:
            return None
        return int(self._server.server_address[1])

    def start(self) -> bool:
        if self._server is not None:
            return True
        snapshot_fn, control_fn = self._snapshot_fn, self._control_fn

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # silence default logging
                pass

            def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path in ("/", "/index.html"):
                    self._send(PAGE_HTML.encode("utf-8"), "text/html; charset=utf-8")
                elif self.path == "/state":
                    try:
                        payload = json.dumps(snapshot_fn()).encode("utf-8")
                    except Exception as exc:  # keep the page alive on snapshot errors
                        payload = json.dumps({"error": str(exc)}).encode("utf-8")
                        self._send(payload, "application/json", 500)
                        return
                    self._send(payload, "application/json")
                else:
                    self._send(b"not found", "text/plain", 404)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                except Exception:
                    body = {}
                action = self.path.lstrip("/")
                if action not in ("pause", "speed", "skip", "continue"):
                    self._send(b"unknown action", "text/plain", 404)
                    return
                try:
                    control_fn(action, body if isinstance(body, dict) else {})
                except Exception:
                    pass
                self._send(b'{"ok": true}', "application/json")

        try:
            self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        except OSError:
            self._server = None
            return False
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        kwargs={"poll_interval": 0.1},
                                        daemon=True, name="match-live-web")
        self._thread.start()
        return True

    def stop(self) -> None:
        if self._server is None:
            return
        server, self._server = self._server, None
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
