"""
Example usage of Bedrock Agent Langfuse integration with streaming support.

This file has been updated to demonstrate two export targets in a single run:

  1. The existing Langfuse / OTLP backend (driven by the OTEL_EXPORTER_OTLP_*
     env vars that ``core/configuration.py`` reads).
  2. Microsoft Agent 365 Observability via the Microsoft OpenTelemetry Distro
     (``microsoft-opentelemetry`` package).

When ``a365`` is configured in ``config.json`` and the env var
``ENABLE_A365_OBSERVABILITY_EXPORTER=true`` is set, every invocation is wrapped
in an A365 ``InvokeAgentScope`` with the required tenant/agent baggage, and
spans flow to both targets.
"""
import time
import boto3
import uuid
import json
from core.timer_lib import timer
from core import instrument_agent_invocation, flush_telemetry
from a365_integration import init_a365_distro, a365_invoke_scope, record_a365_output

@instrument_agent_invocation
def invoke_bedrock_agent(
    inputText: str, agentId: str, agentAliasId: str, sessionId: str, **kwargs
):
    """Invoke a Bedrock Agent with instrumentation for Langfuse."""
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
    
    # For Langfuse specifically but you can add any other observability provider:
    if "langfuse" in config:
        os.environ["OTEL_SERVICE_NAME"] = 'Langfuse'
        os.environ["DEPLOYMENT_ENVIRONMENT"] = config["langfuse"]["environment"]
        project_name = config["langfuse"]["project_name"]
        environment = config["langfuse"]["environment"]
        langfuse_public_key = config["langfuse"]["langfuse_public_key"]
        langfuse_secret_key = config["langfuse"]["langfuse_secret_key"]
        langfuse_api_url = "https://us.cloud.langfuse.com"
        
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

    # --------------------------------------------------------------- #
    # Microsoft OpenTelemetry Distro / Agent 365 setup (optional).
    # When the ``a365`` block is present in config.json we initialize
    # the Distro once and wrap the invocation in an A365 scope.
    # --------------------------------------------------------------- #
    a365_cfg = config.get("a365") if isinstance(config, dict) else None
    use_a365 = bool(a365_cfg and a365_cfg.get("tenant_id") and a365_cfg.get("agent_id"))
    if use_a365:
        init_a365_distro(
            service_name=a365_cfg.get("service_name", "bedrock-agent-sample"),
        )

    def _run_invocation():
        return invoke_bedrock_agent(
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
            streaming=streaming,
            model_id=agent_model_id,
        )

    # Single invocation that works for both streaming and non-streaming.
    # When A365 is enabled we keep the response-handling inside the scope so
    # we can stamp the final assistant text on the InvokeAgentScope's
    # ``gen_ai.output.messages`` attribute (REQUIRED by the A365 schema).
    final_output_text = ""
    if use_a365:
        with a365_invoke_scope(
            tenant_id=a365_cfg["tenant_id"],
            agent_id=a365_cfg["agent_id"],
            bedrock_agent_id=agentId,
            bedrock_agent_alias_id=agentAliasId,
            session_id=sessionId,
            conversation_id=sessionId,
            user_id=userId,
            user_email=config.get("user", {}).get("user_email"),
            user_name=config.get("user", {}).get("user_name"),
            user_question=question,
            endpoint_host=a365_cfg.get("endpoint_host", "bedrock-agent-runtime.amazonaws.com"),
        ) as invoke_scope:
            response = _run_invocation()
            # Aggregate the assistant text from the response so we can record
            # it before the A365 scope ends. This consumes the stream once.
            if isinstance(response, dict):
                if "extracted_completion" in response:
                    final_output_text = str(response["extracted_completion"])
                elif "completion" in response and hasattr(response["completion"], "__iter__"):
                    final_output_text = process_streaming_response(response["completion"])
            record_a365_output(invoke_scope, final_output_text)
    else:
        response = _run_invocation()

    # Handle the response appropriately based on streaming mode
    if isinstance(response, dict) and "error" in response:
        print(f"\nError: {response['error']}")
    elif use_a365 and final_output_text:
        # Already drained inside the scope; just print the aggregated text.
        print("\nAgent response:")
        print(final_output_text)
    elif streaming and isinstance(response, dict) and "completion" in response:
        print("\nAgent response (streaming):")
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
    timer.reset_all()