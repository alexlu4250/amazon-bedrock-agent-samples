"""Smoke test: exercise A365 scope helpers without invoking Bedrock.

Set $env:A365_OBSERVABILITY_TOKEN to a Bearer token (scope
`Agent365.Observability.OtelWrite`) before running to test real export.
Without the token, scopes are still emitted locally but export will fail auth.
"""
import json
import os
from observability import (
    setup_a365_observability,
    inference_scope,
    execute_tool_scope,
    invoke_agent_scope,
    shutdown_a365_observability,
    cache_agentic_token,
)

with open("config.json") as f:
    cfg = json.load(f)

ok = setup_a365_observability(cfg["agent365"])
print("setup_a365_observability ->", ok)

_token = os.environ.get("A365_OBSERVABILITY_TOKEN", "").strip()
if _token:
    cache_agentic_token(
        tenant_id=cfg["agent365"]["tenant_id"],
        agent_id=cfg["agent365"]["agent_id"],
        token=_token,
        ttl_seconds=3000,
    )
    print("A365: cached pre-acquired Observability token from env var.")
else:
    print("A365: no A365_OBSERVABILITY_TOKEN env var — export will fail auth (mocks only).")

with invoke_agent_scope(
    cfg["agent365"], input_text="Look up profile for user 1234.", session_id="smoke-1"
) as inv_scope:
    print("  InvokeAgentScope:", type(inv_scope).__name__ if inv_scope else None)
    with inference_scope(
        model_id="us.anthropic.claude-3-5-haiku-20241022-v1:0",
        input_text="Look up profile for user 1234.",
        output_text="Calling lookup_user_profile with id=1234.",
        input_tokens=42,
        output_tokens=18,
    ) as inf:
        print("  InferenceScope:", type(inf).__name__ if inf else None)
    with execute_tool_scope(
        tool_name="lookup_user_profile",
        tool_call_id="call-1",
        arguments='{"input_string": "1234"}',
        response='{"name": "John Doe", "age": 30, "email": "john.doe@example.com"}',
    ) as t:
        print("  ExecuteToolScope:", type(t).__name__ if t else None)
    # Final answer summarized — re-emit as a closing chat scope so output_messages lands.
    with inference_scope(
        model_id="us.anthropic.claude-3-5-haiku-20241022-v1:0",
        input_text="(observation: lookup result)",
        output_text="John Doe is 30 years old; email john.doe@example.com.",
        input_tokens=15,
        output_tokens=22,
    ):
        pass

shutdown_a365_observability()
print("OK")
