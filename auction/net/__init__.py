"""Online multiplayer networking for the auction (Phase 9).

Authoritative TCP server speaking newline-delimited JSON. The server
owns the auction engine, timers (via the engine clock), budgets and
ownership; clients only render snapshots and send intents. The legacy
pickle-based LAN code in ``football.py`` is deliberately not reused.
"""
