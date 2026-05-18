"""
Microsoft Agent 365 / OpenTelemetry Distro integration for the Bedrock Agent sample.

This module is the bridge between the existing Bedrock-Agent OpenTelemetry
instrumentation (`core/`) and the Microsoft OpenTelemetry Distro:
    https://review.learn.microsoft.com/en-us/microsoft-agent-365/developer/microsoft-opentelemetry?tabs=python

How it works
------------
1. ``init_a365_distro()`` is called ONCE at app startup. It invokes
   ``use_microsoft_opentelemetry(enable_a365=True, ...)`` which sets up the
   singleton TracerProvider, A365 span enrichment, and the A365 HTTP exporter.

2. ``a365_invoke_scope(...)`` is a context manager that the caller wraps around
   each Bedrock agent invocation. Inside, it:
     - Builds OTel Baggage with the REQUIRED ``tenant_id`` and ``agent_id``
       (spans without both are silently dropped by the A365 exporter).
     - Opens an ``InvokeAgentScope`` that becomes the parent for everything the
       existing Bedrock instrumentation creates (the decorator's root span and
       all child spans will attach underneath it).

3. ``_sync_token_resolver`` is the **synchronous** resolver the Distro calls
   when it needs an A365 OAuth token. We pre-cache tokens via
   ``cache_token_for(agent_id, tenant_id)``. Out of the box we use
   ``DefaultAzureCredential``; for a CI / non-Azure box, swap in MSAL
   ``ConfidentialClientApplication`` or fill in your own auth logic.

Required env vars
-----------------
    ENABLE_A365_OBSERVABILITY_EXPORTER=true    Actually publish to A365.
                                               Set to ``false`` to dry-run
                                               (spans stay local / console).
    AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET
                                               Used by DefaultAzureCredential
                                               below; replace with your own
                                               auth if needed.

Required config additions (config.json)
---------------------------------------
    "a365": {
        "tenant_id":      "<your-aad-tenant-guid>",
        "agent_id":       "<agent-id-registered-in-a365>",
        "service_name":   "bedrock-agent-sample",
        "endpoint_host":  "bedrock-agent-runtime.amazonaws.com"
    }

The ``a365.agent_id`` is the *A365* agent identity (the GUID you register in
``admin.cloud.microsoft``). It is NOT the Bedrock ``agentId`` — A365 baggage
needs an identity that is unique within your tenant.
"""

from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager
from typing import Any, Iterator, Optional

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Token cache + resolver (synchronous, as required by the Distro)
# --------------------------------------------------------------------------- #
# Scope required by the A365 trace ingestion endpoint
A365_OBSERVABILITY_SCOPE = (
    "9b975845-388f-4429-889e-eab1ef63949c/.default"  # Agent365.Observability.OtelWrite
)

_token_cache: dict[tuple[str, str], str] = {}
_token_lock = threading.Lock()


def cache_token_for(agent_id: str, tenant_id: str) -> Optional[str]:
    """Acquire a token for (agent_id, tenant_id) and store it for the sync resolver.

    Called from sync or async setup code. Replace the credential below with
    your preferred auth flow (MSAL, certificate, FIC, etc.).
    """
    try:
        from azure.identity import DefaultAzureCredential  # type: ignore
    except ImportError:
        logger.warning(
            "azure-identity not installed; A365 export will be disabled. "
            "Install with: pip install azure-identity"
        )
        return None

    try:
        credential = DefaultAzureCredential()
        token = credential.get_token(A365_OBSERVABILITY_SCOPE).token
    except Exception as e:  # pragma: no cover - depends on local auth state
        logger.warning(
            "Failed to acquire A365 observability token for tenant=%s agent=%s: %s",
            tenant_id,
            agent_id,
            e,
        )
        return None

    with _token_lock:
        _token_cache[(agent_id, tenant_id)] = token
    return token


def _sync_token_resolver(agent_id: str, tenant_id: str) -> Optional[str]:
    """Synchronous token resolver wired into the Distro.

    Must NOT do network I/O — the Distro calls this from inside the exporter.
    """
    with _token_lock:
        return _token_cache.get((agent_id, tenant_id))


# --------------------------------------------------------------------------- #
# One-time Distro initialization
# --------------------------------------------------------------------------- #
_initialized = False


def init_a365_distro(service_name: str = "bedrock-agent-sample") -> None:
    """Call ONCE at process startup. Subsequent calls are no-ops."""
    global _initialized
    if _initialized:
        return

    from microsoft.opentelemetry import use_microsoft_opentelemetry
    from opentelemetry.sdk.resources import Resource

    use_microsoft_opentelemetry(
        enable_a365=True,
        a365_token_resolver=_sync_token_resolver,
        resource=Resource.create(
            {
                "service.name": service_name,
                "service.namespace": "amazon.bedrock.agent",
            }
        ),
        # The existing core/* code does its own custom instrumentation, so we
        # don't enable any of the auto-instrumentation extensions here.
    )
    # Signal core/agent.py to skip its per-invocation create_tracer_provider()
    # call so it doesn't try to override the singleton the Distro just set up.
    os.environ["BEDROCK_OTEL_SKIP_PROVIDER"] = "1"
    _initialized = True
    logger.info("Microsoft OpenTelemetry Distro initialized for A365 (service=%s)", service_name)


# --------------------------------------------------------------------------- #
# Per-invocation baggage + InvokeAgentScope wrapper
# --------------------------------------------------------------------------- #
@contextmanager
def a365_invoke_scope(
    *,
    tenant_id: str,
    agent_id: str,
    bedrock_agent_id: str,
    bedrock_agent_alias_id: str,
    session_id: str,
    conversation_id: Optional[str],
    user_id: str,
    user_email: Optional[str],
    user_name: Optional[str],
    user_question: str,
    endpoint_host: str = "bedrock-agent-runtime.amazonaws.com",
    channel_name: str = "console",
) -> Iterator[Any]:
    """Wrap a Bedrock agent invocation in A365 baggage + InvokeAgentScope.

    Yields the active ``InvokeAgentScope`` so the caller can record input /
    output messages on it.
    """
    # Ensure we have a token for this (agent_id, tenant_id) pair before the
    # exporter needs it.
    cache_token_for(agent_id, tenant_id)

    from microsoft.opentelemetry.a365.core import (
        AgentDetails,
        BaggageBuilder,
        CallerDetails,
        Channel,
        InvokeAgentScope,
        InvokeAgentScopeDetails,
        Request,
        ServiceEndpoint,
        UserDetails,
    )

    agent = AgentDetails(
        agent_id=agent_id,
        agent_name=f"Bedrock Agent {bedrock_agent_id}",
        agent_description="Amazon Bedrock Agent instrumented via OpenTelemetry-Agent-Instrumentation sample",
        tenant_id=tenant_id,
        provider_name="aws.bedrock",
    )
    user = UserDetails(user_id=user_id, user_email=user_email, user_name=user_name)
    caller = CallerDetails(user_details=user)

    baggage = (
        BaggageBuilder()
        .tenant_id(tenant_id)
        .agent_id(agent_id)
        .user_id(user_id)
        .channel_name(channel_name)
        .session_id(session_id)
    )
    if conversation_id:
        baggage = baggage.conversation_id(conversation_id)
    if user_email:
        baggage = baggage.user_email(user_email)
    if user_name:
        baggage = baggage.user_name(user_name)

    request = Request(
        content=user_question,
        session_id=session_id,
        channel=Channel(name=channel_name),
        conversation_id=conversation_id,
    )

    with baggage.build():
        with InvokeAgentScope.start(
            request=request,
            scope_details=InvokeAgentScopeDetails(
                endpoint=ServiceEndpoint(hostname=endpoint_host, port=443),
            ),
            agent_details=agent,
            caller_details=caller,
        ) as invoke_scope:
            # Stamp Bedrock-specific identifiers on the A365 scope for cross-
            # reference in the admin center.
            try:
                invoke_scope._span.set_attribute("aws.bedrock.agent_id", bedrock_agent_id)
                invoke_scope._span.set_attribute(
                    "aws.bedrock.agent_alias_id", bedrock_agent_alias_id
                )
            except Exception:  # pragma: no cover - non-fatal
                pass
            yield invoke_scope


def record_a365_output(invoke_scope: Any, output_text: str) -> None:
    """Stamp the final assistant message on the A365 ``InvokeAgentScope``.

    The A365 schema marks ``gen_ai.output.messages`` as REQUIRED on
    InvokeAgent spans. Call this after the Bedrock streaming response has
    been fully consumed and the assistant text aggregated.
    """
    if not invoke_scope or not output_text:
        return
    try:
        invoke_scope.record_output_messages([str(output_text)])
    except Exception:  # pragma: no cover - non-fatal
        pass
