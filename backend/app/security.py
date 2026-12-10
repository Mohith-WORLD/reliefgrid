import secrets
from typing import Optional
from fastapi import Header, HTTPException, status

from app.config import get_settings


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
