# A365 Observability — best-effort instrumentation (verify against official sample)
"""
OBO token cache for Microsoft Agent 365 Observability.

This module implements an in-memory cache keyed by (tenant_id, agent_id) and a
custom resolver that performs the On-Behalf-Of (OBO) token exchange via MSAL.

Unlike Microsoft Agents Framework / Teams agents, a Bedrock Agent has no
TurnContext.auth.exchange_token() to call. Instead, the calling layer supplies a
user assertion (a JWT acquired from the signed-in user — typically the bearer
token of an inbound API request) via the env var named in config
(`agent365.user_assertion_env`, default A365_USER_ASSERTION). The cache then
exchanges that user assertion for an Observability API token using MSAL OBO.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# Default Observability API scope. Override via config["agent365"]["observability_scope"].
_DEFAULT_OBSERVABILITY_SCOPE = "api://9b975845-388f-4429-889e-eab1ef63949c/.default"
# Refresh tokens 5 min before expiry.
_REFRESH_SKEW_SECONDS = 300


@dataclass
class _CachedToken:
    token: str
    expires_at: float  # epoch seconds


_lock = threading.RLock()
_cache: dict[tuple[str, str], _CachedToken] = {}
_config: dict | None = None


def configure(agent365_config: dict) -> None:
    """Provide the agent365 config block so resolvers can read OBO settings."""
    global _config
    _config = agent365_config or {}


def cache_agentic_token(tenant_id: str, agent_id: str, token: str, ttl_seconds: int = 3600) -> None:
    """Store a pre-acquired Observability API token in the cache."""
    if not tenant_id or not agent_id or not token:
        return
    with _lock:
        _cache[(tenant_id, agent_id)] = _CachedToken(token=token, expires_at=time.time() + ttl_seconds)


def get_cached_agentic_token(agent_id: str, tenant_id: str) -> Optional[str]:
    """A365 token resolver — signature matches `a365_token_resolver` contract.

    Returns a cached token if still valid; otherwise attempts an OBO exchange
    using the user assertion supplied via env var. Returns None on failure
    (the distro will skip export for that identity rather than crash).
    """
    if not agent_id or not tenant_id:
        return None

    with _lock:
        entry = _cache.get((tenant_id, agent_id))
        if entry and entry.expires_at - _REFRESH_SKEW_SECONDS > time.time():
            return entry.token

    token = _acquire_obo_token(tenant_id, agent_id)
    if token:
        cache_agentic_token(tenant_id, agent_id, token)
    return token


def _acquire_obo_token(tenant_id: str, agent_id: str) -> Optional[str]:
    """Acquire an Observability API token using the MSAL OBO flow.

    Requires:
      - agent365.client_id and agent365.client_secret in config
      - A user assertion (signed-in user's JWT) in the env var named by
        agent365.user_assertion_env (default A365_USER_ASSERTION)
    """
    if _config is None:
        logger.warning("A365 token cache: configure() not called; cannot acquire token.")
        return None

    client_id = _config.get("client_id") or os.environ.get("A365_CLIENT_ID", "")
    client_secret = _config.get("client_secret") or os.environ.get("A365_CLIENT_SECRET", "")
    assertion_env = _config.get("user_assertion_env", "A365_USER_ASSERTION")
    user_assertion = os.environ.get(assertion_env, "")
    scope = _config.get("observability_scope", _DEFAULT_OBSERVABILITY_SCOPE)

    if not client_id or not client_secret:
        logger.warning(
            "A365 OBO: client_id/client_secret missing — skipping token exchange for agent=%s tenant=%s",
            agent_id, tenant_id,
        )
        return None
    if not user_assertion:
        logger.warning(
            "A365 OBO: no user assertion in env %s — skipping token exchange for agent=%s tenant=%s",
            assertion_env, agent_id, tenant_id,
        )
        return None

    try:
        import msal  # type: ignore
    except ImportError:
        logger.error("A365 OBO: msal not installed; run `pip install msal`.")
        return None

    try:
        app = msal.ConfidentialClientApplication(
            client_id=client_id,
            client_credential=client_secret,
            authority=f"https://login.microsoftonline.com/{tenant_id}",
        )
        result = app.acquire_token_on_behalf_of(
            user_assertion=user_assertion,
            scopes=[scope],
        )
        if "access_token" in result:
            return result["access_token"]
        logger.error(
            "A365 OBO token exchange failed: %s — %s",
            result.get("error"), result.get("error_description"),
        )
    except Exception as ex:
        logger.exception("A365 OBO token exchange raised: %s", ex)
    return None
