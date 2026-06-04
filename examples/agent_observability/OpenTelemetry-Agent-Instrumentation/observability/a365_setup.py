# A365 Observability — best-effort instrumentation (verify against official sample)
"""
Setup helpers for the Microsoft OpenTelemetry Distro (Agent 365 exporter, OBO mode).

Auth mode: OBO (system-agent / Agent (Non AI Teammate)).
See: https://learn.microsoft.com/en-us/entra/agent-id/agent-on-behalf-of-oauth-flow
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Optional

from . import token_cache

logger = logging.getLogger(__name__)

_initialized = False


def setup_a365_observability(agent365_config: dict) -> bool:
    """Wire the Microsoft OpenTelemetry Distro + A365 exporter (OBO).

    Idempotent: returns False (no-op) if already initialized, if disabled in
    config, or if the distro package isn't installed.
    """
    global _initialized
    if _initialized:
        return False
    if not agent365_config or not agent365_config.get("enabled"):
        logger.info("A365 observability disabled in config; skipping setup.")
        return False

    try:
        from microsoft.opentelemetry import use_microsoft_opentelemetry  # type: ignore
    except ImportError:
        logger.warning(
            "microsoft-opentelemetry not installed; A365 observability disabled. "
            "Run `pip install microsoft-opentelemetry`."
        )
        return False

    token_cache.configure(agent365_config)

    try:
        use_microsoft_opentelemetry(
            enable_a365=True,
            a365_enable_observability_exporter=True,
            a365_use_s2s_endpoint=False,  # OBO path posts to /observability/
            a365_token_resolver=token_cache.get_cached_agentic_token,
        )
        _initialized = True
        logger.info("A365 observability initialized (OBO).")
        return True
    except Exception as ex:
        logger.exception("Failed to initialize A365 observability: %s", ex)
        return False


def shutdown_a365_observability() -> None:
    """Best-effort flush of pending spans on shutdown."""
    if not _initialized:
        return
    try:
        from opentelemetry import trace
        provider = trace.get_tracer_provider()
        if hasattr(provider, "force_flush"):
            provider.force_flush(timeout_millis=10000)
    except Exception as ex:
        logger.warning("A365 flush on shutdown failed: %s", ex)


@contextmanager
def invoke_agent_scope(
    agent365_config: dict,
    *,
    input_text: str,
    session_id: str,
    conversation_id: Optional[str] = None,
):
    """Wrap an agent invocation in BaggageBuilder + InvokeAgentScope.

    No-op (yields None) when A365 is not initialized so existing flows keep
    working unchanged.
    """
    if not _initialized:
        yield None
        return

    try:
        from microsoft.opentelemetry.a365.core import (  # type: ignore
            AgentDetails,
            BaggageBuilder,
            Channel,
            InvokeAgentScope,
            InvokeAgentScopeDetails,
            Request,
            ServiceEndpoint,
        )
    except ImportError:
        yield None
        return

    tenant_id = agent365_config.get("tenant_id", "")
    agent_id = agent365_config.get("agent_id", "")
    blueprint_id = agent365_config.get("agent_blueprint_id", "")

    if not tenant_id or not agent_id:
        logger.debug("A365 scope skipped: missing tenant_id or agent_id.")
        yield None
        return

    agent_details = AgentDetails(
        agent_id=agent_id,
        agent_name=agent365_config.get("agent_name", "Bedrock Agent"),
        agent_description=agent365_config.get("agent_description", ""),
        agentic_user_id=agent365_config.get("agentic_user_id", ""),
        agentic_user_email=agent365_config.get("agentic_user_email", ""),
        agent_blueprint_id=blueprint_id,
        tenant_id=tenant_id,
    )
    request = Request(
        content=input_text,
        session_id=session_id,
        conversation_id=conversation_id or session_id,
        channel=Channel(name="bedrock"),
    )
    # Use the blueprint id (GUID) under .invalid TLD for a URI-safe endpoint.
    endpoint_host = f"{blueprint_id}.agent.invalid" if blueprint_id else "agent.invalid"
    scope_details = InvokeAgentScopeDetails(
        endpoint=ServiceEndpoint(hostname=endpoint_host, port=443),
    )

    baggage = (
        BaggageBuilder()
        .tenant_id(tenant_id)
        .agent_id(agent_id)
        .conversation_id(request.conversation_id)
        .build()
    )
    with baggage:
        with InvokeAgentScope.start(
            request=request,
            scope_details=scope_details,
            agent_details=agent_details,
        ) as scope:
            scope.record_input_messages([input_text])
            yield scope
