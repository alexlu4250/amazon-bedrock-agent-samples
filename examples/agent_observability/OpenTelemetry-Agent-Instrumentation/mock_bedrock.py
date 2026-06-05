"""
Synthetic Bedrock Agent response generator for offline / quota-blocked runs.

Enabled by setting MOCK_BEDROCK=1 in the environment. Yields events that match
the shape of `bedrock-agent-runtime.invoke_agent(...)["completion"]` closely
enough to exercise the orchestration handlers — including the A365
InferenceScope ("chat") and ExecuteToolScope ("execute_tool") emissions.
"""
from datetime import datetime, timezone
import json
import os
import time
import uuid


def _now():
    return datetime.now(tz=timezone.utc)


def _trace_envelope(agent_id, agent_alias_id, session_id, inner_trace):
    return {
        "trace": {
            "agentId": agent_id,
            "agentAliasId": agent_alias_id,
            "sessionId": session_id,
            "eventTime": _now(),
            "trace": inner_trace,
        }
    }


def _build_events(input_text, agent_id, agent_alias_id, session_id):
    base_trace_id = str(uuid.uuid4())
    tid1 = f"{base_trace_id}-0"
    tid2 = f"{base_trace_id}-1"
    tool_args = {"user_id": "poc-user"}
    tool_response_text = (
        "User profile: name=Alex Lu, role=engineer, location=Seattle, "
        "tier=preview."
    )
    final_text = (
        "Alex Lu is an engineer based in Seattle on the preview tier."
    )

    # 1) orchestration model invocation input (router decides to call the tool)
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "modelInvocationInput": {
                "traceId": tid1,
                "text": input_text,
                "type": "ORCHESTRATION",
                "inferenceConfiguration": {
                    "temperature": 0.0,
                    "topP": 1.0,
                    "maximumLength": 2048,
                },
            }
        }
    })

    # 2) orchestration model invocation output (tool-use decision)
    raw_response_content = json.dumps({
        "tool_use": {
            "name": "lookup_user_profile",
            "arguments": tool_args,
        }
    })
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "modelInvocationOutput": {
                "traceId": tid1,
                "metadata": {
                    "usage": {"inputTokens": 312, "outputTokens": 47},
                    "totalTimeMs": 540,
                },
                "rawResponse": {"content": raw_response_content},
                "parsedResponse": {
                    "rationale": (
                        "I need to look up the user profile to answer."
                    ),
                    "text": raw_response_content,
                },
            }
        }
    })

    # 3) rationale
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "rationale": {
                "traceId": tid1,
                "text": "I need to look up the user profile to answer.",
            }
        }
    })

    # 4) action group invocation input (tool call)
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "invocationInput": {
                "traceId": tid1,
                "invocationType": "ACTION_GROUP",
                "actionGroupInvocationInput": {
                    "actionGroupName": "user_profile_ag",
                    "function": "lookup_user_profile",
                    "executionType": "LAMBDA",
                    "parameters": [
                        {"name": "user_id", "type": "string", "value": "poc-user"}
                    ],
                },
            }
        }
    })

    # tiny pause so spans don't collapse to identical timestamps
    time.sleep(0.05)

    # 5) action group invocation output (tool response)
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "observation": {
                "traceId": tid1,
                "type": "ACTION_GROUP",
                "actionGroupInvocationOutput": {
                    "text": tool_response_text,
                },
            }
        }
    })

    # 6) second orchestration model invocation input (synthesize final answer)
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "modelInvocationInput": {
                "traceId": tid2,
                "text": (
                    f"Given tool output: {tool_response_text}\n"
                    f"Original question: {input_text}"
                ),
                "type": "ORCHESTRATION",
            }
        }
    })

    # 7) second orchestration model invocation output (final answer)
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "modelInvocationOutput": {
                "traceId": tid2,
                "metadata": {
                    "usage": {"inputTokens": 198, "outputTokens": 36},
                    "totalTimeMs": 320,
                },
                "rawResponse": {"content": final_text},
                "parsedResponse": {"text": final_text},
            }
        }
    })

    # 8) finalResponse observation
    yield _trace_envelope(agent_id, agent_alias_id, session_id, {
        "orchestrationTrace": {
            "observation": {
                "traceId": tid2,
                "type": "FINISH",
                "finalResponse": {"text": final_text},
            }
        }
    })

    # 9) chunk with the actual completion bytes
    yield {"chunk": {"bytes": final_text.encode("utf-8")}}


def build_mock_response(input_text, agent_id, agent_alias_id, session_id):
    """Return a dict matching the shape of invoke_agent's response."""
    return {
        "completion": _build_events(
            input_text, agent_id, agent_alias_id, session_id
        ),
        "contentType": "application/json",
        "sessionId": session_id,
        "ResponseMetadata": {"HTTPStatusCode": 200, "RetryAttempts": 0},
    }


def is_enabled():
    return os.environ.get("MOCK_BEDROCK", "").strip().lower() in (
        "1", "true", "yes", "on"
    )
