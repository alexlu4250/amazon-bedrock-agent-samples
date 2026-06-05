"""
Example usage of Bedrock Agent Langfuse integration with streaming support.
"""
import time
import boto3
import uuid
import json
from core.timer_lib import timer
from core import instrument_agent_invocation, flush_telemetry
# A365 Observability — best-effort instrumentation (verify against official sample)
from observability import (
    setup_a365_observability,
    shutdown_a365_observability,
    install_a365_payload_dumper,
    install_otel_file_exporter,
)
from observability.a365_setup import invoke_agent_scope as a365_invoke_agent_scope

@instrument_agent_invocation
def invoke_bedrock_agent(
    inputText: str, agentId: str, agentAliasId: str, sessionId: str, **kwargs
):
    """Invoke a Bedrock Agent with instrumentation for Langfuse."""
    # MOCK_BEDROCK=1 short-circuits the real API and returns a synthetic
    # response so the trace handlers (and A365 InferenceScope / ExecuteToolScope)
    # still fire when Bedrock quota is exhausted.
    from mock_bedrock import is_enabled as _mock_enabled, build_mock_response
    if _mock_enabled():
        print("MOCK_BEDROCK=1 -> returning synthetic invoke_agent response.")
        return build_mock_response(inputText, agentId, agentAliasId, sessionId)

    # Create Bedrock client
    bedrock_rt_client = boto3.client("bedrock-agent-runtime")
    use_streaming = kwargs.get("streaming", False)
    invoke_params = {
        "inputText": inputText,
        "agentId": agentId,
        "agentAliasId": agentAliasId,
        "sessionId": sessionId,
        "enableTrace": True,  # Required for instrumentation
    }

    # Add streaming configurations if needed
    if use_streaming:
        invoke_params["streamingConfigurations"] = {
            "applyGuardrailInterval": 10,
            "streamFinalResponse": use_streaming,
        }
    response = bedrock_rt_client.invoke_agent(**invoke_params)
    return response

def process_streaming_response(stream):
    """Process a streaming response from Bedrock Agent."""
    full_response = ""
    try:
        for event in stream:
            # Convert event to dictionary if it's a botocore Event object
            event_dict = (
                event.to_response_dict()
                if hasattr(event, "to_response_dict")
                else event
            )
            if "chunk" in event_dict:
                chunk_data = event_dict["chunk"]
                if "bytes" in chunk_data:
                    output_bytes = chunk_data["bytes"]
                    # Convert bytes to string if needed
                    if isinstance(output_bytes, bytes):
                        output_text = output_bytes.decode("utf-8")
                    else:
                        output_text = str(output_bytes)
                    full_response += output_text
    except Exception as e:
        print(f"\nError processing stream: {e}")
    return full_response

if __name__ == "__main__":
    import os
    import base64
    start = time.time()
    with open('config.json', 'r') as config_file:
        config = json.load(config_file)

    # A365 Observability — best-effort instrumentation (verify against official sample)
    # A365 auth mode: obo — see: https://learn.microsoft.com/en-us/entra/agent-id/agent-on-behalf-of-oauth-flow
    a365_config = config.get("agent365", {})
    a365_enabled = bool(a365_config.get("enabled"))
    # Env override: A365_DISABLED=1 forces Pull-mode (no in-process A365 SDK).
    # Bedrock traces still export to otel_spans.jsonl via the vendor-neutral
    # OTel file exporter; that file is consumable by an out-of-process
    # pipeline (e.g. ADF + Azure Function) that adds A365 fields and ships to
    # the A365 Observability platform.
    if os.environ.get("A365_DISABLED", "").strip() in ("1", "true", "True"):
        a365_enabled = False
    # Truncate previous capture files so each run starts clean.
    _a365_path = os.environ.get("A365_EXPORT_DUMP_PATH", "a365_export.jsonl")
    _bedrock_path = os.environ.get("BEDROCK_TRACES_DUMP_PATH", "bedrock_traces.jsonl")
    _otel_path = os.environ.get("OTEL_SPANS_DUMP_PATH", "otel_spans.jsonl")
    for _p in (_a365_path, _bedrock_path, _otel_path):
        try:
            open(_p, "w", encoding="utf-8").close()
        except Exception:
            pass
    if a365_enabled:
        # Must install BEFORE setup_a365_observability so the patched __init__
        # runs when the exporter is constructed.
        install_a365_payload_dumper(_a365_path)
        setup_a365_observability(a365_config)
    # Vendor-neutral OTel span dump — captures what any OTLP backend would
    # receive. Idempotent; safe to call before AND after provider setup.
    install_otel_file_exporter(_otel_path)

    # Direct-token path: when A365_OBSERVABILITY_TOKEN is set, skip OBO and
    # use the pre-acquired Bearer token (with scope Agent365.Observability.OtelWrite).
    if a365_enabled:
        _direct_token = os.environ.get("A365_OBSERVABILITY_TOKEN", "").strip()
        if _direct_token:
            from observability import cache_agentic_token
            cache_agentic_token(
                tenant_id=a365_config.get("tenant_id", ""),
                agent_id=a365_config.get("agent_id", ""),
                token=_direct_token,
                ttl_seconds=3000,  # ~50 min; re-export with a fresh token after this
            )
            print("A365: cached pre-acquired Observability token from env var.")

    langfuse_config = config.get("langfuse", {})
    langfuse_enabled = bool(langfuse_config.get("enabled"))
    project_name = langfuse_config.get("project_name", "")
    environment = langfuse_config.get("environment", "")
    langfuse_public_key = langfuse_config.get("langfuse_public_key", "")
    langfuse_secret_key = langfuse_config.get("langfuse_secret_key", "")
    langfuse_api_url = "https://us.cloud.langfuse.com"

    if langfuse_enabled:
        os.environ["OTEL_SERVICE_NAME"] = 'Langfuse'
        os.environ["DEPLOYMENT_ENVIRONMENT"] = environment
        
        # Create auth header
        auth_token = base64.b64encode(
            f"{langfuse_public_key}:{langfuse_secret_key}".encode()
        ).decode()
        
        # Set OpenTelemetry environment variables for Langfuse
        os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = f"{langfuse_api_url}/api/public/otel/v1/traces"
        os.environ["OTEL_EXPORTER_OTLP_HEADERS"] = f"Authorization=Basic {auth_token}"

    # Agent configuration
    agentId = config["agent"]["agentId"]
    agentAliasId = config["agent"]["agentAliasId"]
    sessionId = f"session-{int(time.time())}"

    # User information
    userId = config["user"]["userId"]  
    agent_model_id = config["user"]["agent_model_id"]
    
    # Tags for filtering in Langfuse
    tags = ["bedrock-agent", "example", "development"]
    
    # Generate a custom trace ID
    trace_id = str(uuid.uuid4())
    
    # Prompt
    question = config["question"]["question"] # your prompt to the agent
    streaming = False # Set streaming mode: True for streaming final response, False for non-streaming

    # Single invocation that works for both streaming and non-streaming.
    # A365 Observability — best-effort instrumentation (verify against official sample)
    # Wrap the invocation in InvokeAgentScope so the turn shows up in MAC. No-op
    # when A365 is disabled in config.
    with a365_invoke_agent_scope(
        a365_config,
        input_text=question,
        session_id=sessionId,
        conversation_id=sessionId,
    ) as a365_scope:
        response = invoke_bedrock_agent(
            inputText=question,
            agentId=agentId,
            agentAliasId=agentAliasId,
            sessionId=sessionId,
            show_traces=True,
            SAVE_TRACE_LOGS=True,
            userId=userId,
            tags=tags,
            trace_id=trace_id,
            project_name=project_name,
            environment=environment,
            langfuse_public_key=langfuse_public_key,
            langfuse_secret_key=langfuse_secret_key,
            langfuse_api_url=langfuse_api_url,
            # Need a real SDK TracerProvider whenever A365 isn't installing one,
            # otherwise otel_spans.jsonl stays empty (Pull-mode breaks).
            configure_tracer_provider=not a365_enabled,
            streaming=streaming,
            model_id=agent_model_id,
        )

    # Handle the response appropriately based on streaming mode
    if isinstance(response, dict) and "error" in response:
        print(f"\nError: {response['error']}")
    elif streaming and isinstance(response, dict) and "completion" in response:
        print("\n🤖 Agent response (streaming):")
        if "extracted_completion" in response:
            print(response["extracted_completion"])
        else:
            process_streaming_response(response["completion"])
    else:
        # Non-streaming response
        print("\n🤖 Agent response:")
        if isinstance(response, dict) and "extracted_completion" in response:
            print(response["extracted_completion"])
        elif (
            isinstance(response, dict) 
            and "completion" in response
            and hasattr(response["completion"], "__iter__")
        ):
            print("Processing completion:")
            full_response = process_streaming_response(response["completion"])
            print(f"\nFull response: {full_response}")
        else:
            print("Raw response:")
            print(f"{response}")

    # Flush telemetry data
    flush_telemetry()
    # A365 Observability — best-effort instrumentation (verify against official sample)
    shutdown_a365_observability()
    timer.reset_all()