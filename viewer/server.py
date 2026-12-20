"""Standalone 2D viewer server for FIFA-69 spatial matches.

Run:  python -m viewer.server [--port 8765] [--duration 90] [--open]

Serves viewer/page.html plus a small JSON API around one MatchSession.
The HTTP layer only starts/pauses/steps the background session thread;
spatial_engine.py remains the sole simulation. Binds to 127.0.0.1 only.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tui.pitch_view import POSITIONS
from viewer.session import MatchSession, league_names, team_names

PAGE_PATH = pathlib.Path(__file__).resolve().parent / "page.html"


class ViewerServer:
    """HTTP front-end for a single MatchSession (one match at a time)."""

    def __init__(self, duration_minutes: float = 90.0, host: str = "127.0.0.1",
                 port: int = 8765, base_pace: float = 1.0):
        self.session = MatchSession(duration_minutes=duration_minutes,
                                    base_pace=base_pace)
        self.host = host
        self._requested_port = int(port)
        self.port: int | None = None
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        if self._server is not None:
            return True
        session = self.session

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

            def _json(self, payload, status: int = 200) -> None:
                self._send(json.dumps(payload).encode("utf-8"),
                           "application/json", status)

            def do_GET(self):
                if self.path in ("/", "/index.html"):
                    try:
                        body = PAGE_PATH.read_bytes()
                    except OSError as exc:
                        self._send(str(exc).encode("utf-8"), "text/plain", 500)
                        return
                    self._send(body, "text/html; charset=utf-8")
                elif self.path == "/state":
                    try:
                        self._json(session.state_dict())
                    except Exception as exc:  # keep the page alive on errors
                        self._json({"error": str(exc)}, 500)
                elif self.path == "/teams":
                    leagues = league_names()
                    self._json({
                        "leagues": leagues,
                        "teams": {lg: team_names(lg) for lg in leagues},
                        "formations": sorted(POSITIONS.keys()),
                    })
                else:
                    self._send(b"not found", "text/plain", 404)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                except Exception:
                    body = {}
                if not isinstance(body, dict):
                    body = {}
                action = self.path.lstrip("/")
                try:
                    if action == "start":
                        state = session.start(
                            body.get("home") or "Arsenal",
                            body.get("away") or "Chelsea",
                            body.get("home_formation") or "4-3-3",
                            body.get("away_formation") or "4-3-3",
                            seed=body.get("seed"),
                            home_league=body.get("home_league") or "Premier League",
                            away_league=body.get("away_league") or "Premier League")
                    elif action == "pause":
                        if "paused" in body:
                            session.set_paused(bool(body["paused"]))
                        else:
                            session.toggle_paused()
                        state = session.state_dict()
                    elif action == "speed":
                        session.set_speed(body.get("speed", 1))
                        state = session.state_dict()
                    elif action == "restart":
                        state = session.restart()
                    elif action == "stop":
                        session.stop()
                        state = session.state_dict()
                    else:
                        self._send(b"unknown action", "text/plain", 404)
                        return
                except Exception as exc:
                    self._json({"error": str(exc)}, 400)
                    return
                self._json(state)

        try:
            self._server = ThreadingHTTPServer(
                (self.host, self._requested_port), Handler)
        except OSError:
            self._server = None
            return False
        self.port = int(self._server.server_address[1])
        self._server.daemon_threads = True
        self._thread = threading.Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.1},
            daemon=True, name="viewer-server")
        self._thread.start()
        return True

    def stop(self) -> None:
        self.session.stop()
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

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="FIFA-69 2D live match viewer")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--duration", type=float, default=90.0,
                        help="match duration in engine minutes (default 90)")
    parser.add_argument("--no-open", action="store_true",
                        help="do not open a browser window")
    parser.add_argument("--pace", type=float, default=1.0,
                        help="match-seconds per real second at 1x (default 1.0 = real time)")
    args = parser.parse_args(argv)

    server = ViewerServer(duration_minutes=args.duration, port=args.port,
                          base_pace=args.pace)
    if not server.start():
        print(f"Could not bind 127.0.0.1:{args.port} — is another viewer running?")
        return 1
    print(f"FIFA-69 2D viewer running at {server.url}  (Ctrl+C to stop)")
    if not args.no_open:
        try:
            webbrowser.open(server.url)
        except Exception:
            pass
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\nStopping viewer…")
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
