"""Synchronous auction client with a background reader thread.

Used by the TUI online screen and by tests. Messages are newline-
delimited JSON; incoming ``state`` snapshots update ``last_state`` and
are also queued for consumers that want every transition.
"""

from __future__ import annotations

import queue
import socket
import threading
import time
import uuid

from auction.net.protocol import decode_message, encode_message


class AuctionClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9999, timeout: float = 10.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock: socket.socket | None = None
        self.messages: queue.Queue[dict] = queue.Queue()
        self.last_state: dict | None = None
        self.welcome: dict | None = None
        self.closed = False
        self._reader: threading.Thread | None = None
        self._send_lock = threading.Lock()

    def connect(self) -> None:
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        # The timeout is only for establishing the connection. Leaving it
        # on the socket kills the reader thread after `timeout` idle
        # seconds (socket.timeout in makefile iteration), silently
        # freezing last_state while sends still work -- blocking reads
        # are what a long-lived game client needs.
        self.sock.settimeout(None)
        self._reader = threading.Thread(target=self._read_loop, daemon=True, name="auction-client")
        self._reader.start()

    def _read_loop(self) -> None:
        try:
            with self.sock.makefile("rb") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        msg = decode_message(line)
                    except Exception:
                        continue
                    self.messages.put(msg)
                    if msg.get("type") == "state":
                        self.last_state = msg.get("state")
                    elif msg.get("type") == "welcome":
                        self.welcome = msg
        except (OSError, ValueError):
            pass
        finally:
            self.closed = True

    def send(self, obj: dict) -> None:
        if self.sock is None:
            raise ConnectionError("Not connected")
        with self._send_lock:
            self.sock.sendall(encode_message(obj))

    def new_bid_id(self) -> str:
        return uuid.uuid4().hex

    def wait_for(self, predicate, timeout: float = 10.0) -> dict | None:
        """Wait until predicate(message_dict) is true for a queued message."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                msg = self.messages.get(timeout=0.2)
            except queue.Empty:
                continue
            if predicate(msg):
                return msg
        return None

    def wait_for_state(self, predicate, timeout: float = 10.0) -> dict | None:
        if self.last_state is not None and predicate(self.last_state):
            return self.last_state
        msg = self.wait_for(
            lambda m: m.get("type") == "state" and predicate(m.get("state") or {}), timeout)
        return msg.get("state") if msg else None

    def drain_states(self) -> list[dict]:
        """All queued messages non-blockingly (for the TUI refresh loop)."""
        out = []
        while True:
            try:
                out.append(self.messages.get_nowait())
            except queue.Empty:
                return out

    def close(self) -> None:
        self.closed = True
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
