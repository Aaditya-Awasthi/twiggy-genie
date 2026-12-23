"""Bearer-token check for the /mcp endpoint, applied before any MCP message is handled."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.security import TokenError, decode_access_token


class BearerAuthMiddleware:
    """Reject requests without a valid, unexpired token. The same JWT works for REST and MCP."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        scheme, _, token = headers.get("authorization", "").partition(" ")
        try:
            if scheme.lower() != "bearer" or not token:
                raise TokenError("missing bearer token")
            decode_access_token(token.strip())
        except TokenError:
            response = JSONResponse(
                {"error": {"code": "unauthorized", "message": "Missing or invalid bearer token"}},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
