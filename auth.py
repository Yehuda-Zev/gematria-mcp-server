"""Reject every request that does not carry the bearer key."""
import hmac
import os

API_KEY = os.environ.get("GEMATRIA_API_KEY", "MCON_368")


class RequireKey:
    """ASGI middleware. It runs before routing, so unknown paths get 401 too."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        given = dict(scope.get("headers", [])).get(b"authorization", b"")
        if scope["type"] == "http" and hmac.compare_digest(
                given, f"Bearer {API_KEY}".encode()):
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": 401, "headers": [
            (b"content-type", b"application/json"),
            (b"www-authenticate", b"Bearer")]})
        await send({"type": "http.response.body",
                    "body": b'{"error": "missing or wrong API key"}'})
