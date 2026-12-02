import time
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from .config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limiter, in-process. Use Redis-backed limiter when running multiple workers
    (see docs/architecture: the interface is isolated here)."""

    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        if not s.rate_limit_enabled:
            return await call_next(request)
        path = request.url.path
        is_auth = path.startswith("/api/v1/auth/") and request.method == "POST"
        limit = s.auth_rate_limit_per_minute if is_auth else s.rate_limit_per_minute
        key = f"{request.client.host if request.client else 'anon'}:{'auth' if is_auth else 'api'}"
        t = time.monotonic()
        q = self.hits[key]
        while q and t - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse({"success": False, "error": {"code": "rate_limited",
                                 "message": "Too many requests", "details": None}},
                                status_code=429, headers={"Retry-After": "60"})
        q.append(t)
        return await call_next(request)
