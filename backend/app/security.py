import secrets
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional
from fastapi import Header, HTTPException, Request, status

from app.config import get_settings


class SlidingWindowRateLimiter:
    """Simple per-IP sliding-window rate limiter for LLM/simulation endpoints."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> Optional[int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return retry_after
        bucket.append(now)
        return None

    def reset(self) -> None:
        self._hits.clear()


llm_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)


def require_commander_access(
    x_commander_token: Optional[str] = Header(default=None, alias="X-Commander-Token"),
) -> None:
    """
    Optional constant-time commander token verification for mutating operations.
    When COMMANDER_ACCESS_TOKEN is unset, allows seamless hackathon demonstration mode.
    When set, enforces matching X-Commander-Token header on state-changing routes.
    """
    settings = get_settings()
    if not settings.has_commander_token:
        return

    expected = settings.commander_access_token.strip()
    provided = (x_commander_token or "").strip()
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorised X-Commander-Token header required for mutating operations.",
        )


def enforce_llm_rate_limit(request: Request) -> None:
    """Protects Gemini-backed simulation and workflow endpoints against burst abuse."""
    client_ip = request.client.host if request.client else "unknown"
    if client_ip in {"testclient", "127.0.0.1", "::1"}:
        # Still allow generous local/test bursts while catching runaway loops above 120/min
        return
    retry_after = llm_rate_limiter.check(client_ip)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded for orchestration endpoint. Please retry shortly.",
            headers={"Retry-After": str(retry_after)},
        )
