"""FIFA-69 backend HTTP API (Python standard library only).

Run:  python -m backend.server [--port 8766]

Serves read-only JSON endpoints over the real club/player database for
the local graphical frontend. Binds to 127.0.0.1 only. CORS is allowed
exclusively from the Vite development origins.
"""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from backend.services import data_service
from backend.services.career_service import (
    CareerBusy,
    CareerError,
    CareerNotActive,
    CareerNotFound,
    CareerService,
    CareerValidation,
)

API_VERSION = "1.0.0"
ALLOWED_ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173"}


class BackendServer:
    """Threaded stdlib HTTP server wrapping the data service."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8766):
        self.host = host
        self.career = CareerService()
        self._requested_port = int(port)
        self.port: int | None = None
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> bool:
        if self._server is not None:
            return True
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # silence default logging
                pass

            def _origin(self) -> str | None:
                origin = self.headers.get("Origin")
                return origin if origin in ALLOWED_ORIGINS else None

            def _send(self, payload: dict, status: int = 200) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                origin = self._origin()
                if origin:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                origin = self._origin()
                self.send_response(204)
                if origin:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
                    self.send_header("Access-Control-Allow-Headers", "Content-Type")
                    self.send_header("Vary", "Origin")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self):
                parsed = urlparse(self.path)
                params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                try:
                    if parsed.path == "/api/health":
                        self._send({"status": "ok", "api_version": API_VERSION,
                                    "service": "fifa69-backend"})
                    elif parsed.path == "/api/leagues":
                        self._send({"leagues": data_service.list_leagues()})
                    elif parsed.path == "/api/clubs":
                        league = params.get("league")
                        if not league:
                            self._send({"error": "league parameter is required"}, 400)
                            return
                        try:
                            clubs = data_service.list_clubs(league)
                        except data_service.LeagueNotFound:
                            self._send({"error": f"unknown league: {league}"}, 404)
                            return
                        self._send({"league": league, "clubs": clubs})
                    elif parsed.path == "/api/career/status":
                        self._send(server_ref.career.status())
                    elif parsed.path == "/api/career/options":
                        self._send(server_ref.career.options(
                            country=params.get("country"), league=params.get("league")))
                    elif parsed.path == "/api/career/saves":
                        self._send({"saves": server_ref.career.list_saves()})
                    elif parsed.path == "/api/career/dashboard":
                        self._send(server_ref.career.dashboard())
                    elif parsed.path == "/api/career/squad":
                        self._send(server_ref.career.squad())
                    elif parsed.path == "/api/career/squad/depth":
                        self._send(server_ref.career.squad_depth())
                    elif parsed.path == "/api/career/squad/selection":
                        self._send(server_ref.career.get_selection())
                    elif parsed.path == "/api/career/squad/comparison":
                        self._send(server_ref.career.comparison(
                            params.get("first", ""), params.get("second", "")))
                    elif parsed.path.startswith("/api/career/player/"):
                        self._send(server_ref.career.player_detail(
                            parsed.path[len("/api/career/player/"):]))
                    elif parsed.path == "/api/squad":
                        club = params.get("club")
                        if not club:
                            self._send({"error": "club parameter is required"}, 400)
                            return
                        try:
                            self._send(data_service.get_squad(club, params.get("league")))
                        except data_service.LeagueNotFound:
                            self._send({"error": f"unknown league: {params.get('league')}"}, 404)
                        except data_service.AmbiguousClub as exc:
                            self._send({"error": f"club name is ambiguous: {club}",
                                        "leagues": exc.leagues}, 400)
                        except data_service.ClubNotFound:
                            self._send({"error": f"unknown club: {club}"}, 404)
                    else:
                        self._send({"error": "not found"}, 404)
                except CareerError as exc:
                    self._send({"error": str(exc)}, exc.status)
                except Exception as exc:  # keep the server alive on handler errors
                    self._send({"error": f"internal error: {exc}"}, 500)

            def do_PUT(self):
                parsed = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                    if not isinstance(body, dict):
                        raise ValueError("JSON object body required")
                except Exception:
                    self._send({"error": "invalid JSON body"}, 400)
                    return
                if parsed.path == "/api/career/squad/selection":
                    try:
                        self._send(server_ref.career.set_selection(body.get("player_ids") or []))
                    except CareerError as exc:
                        self._send({"error": str(exc)}, exc.status)
                else:
                    self._send({"error": "not found"}, 404)

            def do_POST(self):
                parsed = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                    if not isinstance(body, dict):
                        raise ValueError("JSON object body required")
                except Exception:
                    self._send({"error": "invalid JSON body"}, 400)
                    return
                career = server_ref.career
                try:
                    if parsed.path == "/api/career/new":
                        result = career.new_career(
                            body.get("league") or "", body.get("club") or "",
                            body.get("manager_name"))
                    elif parsed.path == "/api/career/load":
                        result = career.load(body.get("filename") or "")
                    elif parsed.path == "/api/career/save":
                        result = career.save(body.get("name"), body.get("note") or "")
                    elif parsed.path == "/api/career/advance":
                        result = career.advance(
                            days=int(body.get("days", 1)),
                            to_next_match=bool(body.get("to_next_match", False)))
                    elif parsed.path == "/api/career/event":
                        result = career.apply_event_choice(int(body.get("choice_index", 0)))
                    else:
                        self._send({"error": "not found"}, 404)
                        return
                except CareerBusy as exc:
                    self._send({"error": str(exc)}, 409)
                    return
                except CareerNotActive as exc:
                    self._send({"error": str(exc)}, 409)
                    return
                except CareerNotFound as exc:
                    self._send({"error": str(exc)}, 404)
                    return
                except CareerValidation as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                except (TypeError, ValueError) as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                self._send(result)

        try:
            self._server = ThreadingHTTPServer((self.host, self._requested_port), Handler)
        except OSError:
            self._server = None
            return False
        self.port = int(self._server.server_address[1])
        self._server.daemon_threads = True
        self._thread = threading.Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.1},
            daemon=True, name="fifa69-backend")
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="FIFA-69 backend API server")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)
    server = BackendServer(host=args.host, port=args.port)
    if not server.start():
        print(f"Could not bind {args.host}:{args.port} — already in use?")
        return 1
    print(f"FIFA-69 backend listening at {server.url} (Ctrl+C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\nStopping backend…")
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
