import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.config import Settings
from app.security import SlidingWindowRateLimiter
from app.services.llm import agenerate_agent_reasoning


def test_security_headers_present(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "geolocation=()" in res.headers.get("permissions-policy", "")
    csp = res.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp


def test_sliding_window_rate_limiter_blocks_burst():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check("203.0.113.10") is None
    assert limiter.check("203.0.113.10") is None
    retry = limiter.check("203.0.113.10")
    assert retry is not None and retry >= 1
    assert limiter.check("203.0.113.11") is None


def test_strict_cors_origins_never_wildcard(monkeypatch):
    monkeypatch.setenv("VERCEL_URL", "reliefgrid-preview.vercel.app")
    settings = Settings(cors_origins="http://localhost:5173")
    origins = settings.cors_origin_list
    assert "*" not in origins
    assert "http://localhost:5173" in origins
    assert "https://reliefgrid-preview.vercel.app" in origins


def test_commander_token_guard_enforced_when_configured(client):
    protected_settings = Settings(commander_access_token="secret-cmd-token-123")
    with patch("app.security.get_settings", return_value=protected_settings):
        # Missing token -> 401
        res_missing = client.post("/api/simulation/pause")
        assert res_missing.status_code == 401

        # Wrong token -> 401
        res_wrong = client.post("/api/simulation/pause", headers={"X-Commander-Token": "wrong"})
        assert res_wrong.status_code == 401

        # Valid token -> 200
        res_ok = client.post(
            "/api/simulation/pause",
            headers={"X-Commander-Token": "secret-cmd-token-123"},
        )
        assert res_ok.status_code == 200


@pytest.mark.asyncio
async def test_agenerate_agent_reasoning_gemini_and_timeout_fallback():
    mock_settings = Settings(gemini_api_key="fake-test-key", gemini_model="gemini-2.5-flash")

    fake_response = SimpleNamespace(text="Verified Hyderabad flood dispatch summary.")
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = fake_response

    with (
        patch("app.services.llm.get_settings", return_value=mock_settings),
        patch("google.genai.Client", return_value=fake_client),
    ):
        text, mode = await agenerate_agent_reasoning(
            "Disaster Intelligence Agent",
            "context",
            "deterministic fallback",
        )
        assert mode == "LLM_GEMINI"
        assert "Hyderabad" in text

    async def slow_to_thread(*_args, **_kwargs):
        await asyncio.sleep(0.2)
        return ("too late", "LLM_GEMINI")

    with (
        patch("app.services.llm.get_settings", return_value=mock_settings),
        patch("app.services.llm.asyncio.to_thread", side_effect=slow_to_thread),
    ):
        text_fb, mode_fb = await agenerate_agent_reasoning(
            "Disaster Intelligence Agent",
            "context",
            "deterministic fallback",
            timeout_seconds=0.02,
        )
        assert mode_fb == "DETERMINISTIC_FALLBACK"
        assert "deterministic fallback" in text_fb
