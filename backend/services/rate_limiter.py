"""Simple in-memory rate limiter (per client IP)."""
import time
from collections import defaultdict
from fastapi import Request, HTTPException

_WINDOW_SEC = 60
_LIMITS = {
    "login": 10,
    "chat": 30,
}


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    def __init__(self):
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, bucket: str, key: str, limit: int):
        now = time.time()
        window_start = now - _WINDOW_SEC
        hits = [t for t in self._hits[f"{bucket}:{key}"] if t > window_start]
        if len(hits) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a minute and try again.",
            )
        hits.append(now)
        self._hits[f"{bucket}:{key}"] = hits


limiter = RateLimiter()


def rate_limit_login(request: Request):
    limiter.check("login", _client_ip(request), _LIMITS["login"])


def rate_limit_chat(request: Request):
    limiter.check("chat", _client_ip(request), _LIMITS["chat"])
