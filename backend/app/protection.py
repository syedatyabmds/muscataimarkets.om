"""Limits on public submissions, and a log line for each that holds no personal data."""

import ipaddress
import logging
import time
from collections import defaultdict, deque

from starlette.responses import JSONResponse

MAX_BODY_BYTES = 64 * 1024
MAX_REQUESTS = 10
PER_SECONDS = 600

log = logging.getLogger("forms")


class RateLimiter:
    """Counts requests per visitor in memory, so the app must run as one process."""

    def __init__(self) -> None:
        self.visits: dict[str, deque[float]] = defaultdict(deque)
        self.next_cleanup = 0.0

    def allow(self, visitor: str, now: float) -> bool:
        cutoff = now - PER_SECONDS
        if now >= self.next_cleanup:
            self.visits = defaultdict(
                deque, {v: times for v, times in self.visits.items() if times[-1] > cutoff}
            )
            self.next_cleanup = now + PER_SECONDS

        times = self.visits[visitor]
        while times and times[0] <= cutoff:
            times.popleft()
        if len(times) >= MAX_REQUESTS:
            return False
        times.append(now)
        return True


def visitor_id(scope) -> str:
    """The visitor's address; for IPv6 the /64 network, which one visitor usually holds."""
    host = scope["client"][0] if scope.get("client") else "unknown"
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if address.version == 6:
        return str(ipaddress.ip_network((address, 64), strict=False))
    return host


async def read_body(receive) -> bytes | None:
    """The whole body, or None once it passes the size limit or the visitor leaves."""
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            return None
        body += message.get("body", b"")
        if len(body) > MAX_BODY_BYTES:
            return None
        if not message.get("more_body"):
            return bytes(body)


class Protection:
    def __init__(self, app, limiter: RateLimiter) -> None:
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        started = time.monotonic()
        status = 500

        async def send_and_note_status(message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.respond(scope, receive, send_and_note_status, started)
        finally:
            milliseconds = (time.monotonic() - started) * 1000
            log.info("POST %r %s %.0fms", scope["path"][:100], status, milliseconds)

    async def respond(self, scope, receive, send, now: float) -> None:
        if not self.limiter.allow(visitor_id(scope), now):
            response = JSONResponse(
                {"detail": "Too many requests"}, 429, {"Retry-After": str(PER_SECONDS)}
            )
            await response(scope, receive, send)
            return

        body = await read_body(receive)
        if body is None:
            await JSONResponse({"detail": "Request too large"}, 413)(scope, receive, send)
            return

        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)
