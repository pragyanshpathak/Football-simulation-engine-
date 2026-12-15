"""Browser version of Multiplayer Auction (Phase 12 MVP).

A stdlib-only HTTP bridge in front of the authoritative TCP auction
server (``auction.net.server``): each browser session gets its own
internal client connection, so all bidding rules, AI behaviour and
timers are exactly the tested engine/server logic. Serve with::

    python -m auction.web.server --port 8080

and expose it to friends with a tunnel (e.g. Cloudflare Tunnel) or any
static hosting of this process -- friends then only need the URL and
a room code, nothing installed.
"""
